from django.db import models
from django.urls import reverse
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db.models.signals import post_save
from django.dispatch import receiver
from mapbox_location_field.models import LocationField
from ckeditor_uploader.fields import RichTextUploadingField
import uuid


class UserProfile(models.Model):
    """
    One row per Django auth.User, holding the role used for RBAC.
    Created automatically for every user via the post_save signal below,
    so admin.py-registered/superuser accounts created before this phase
    still get a profile (defaulting to 'admin' for superusers, 'user'
    otherwise) the first time they're touched.
    """
    ROLE_CHOICES = (
        ('admin', 'Admin'),
        ('organizer', 'Organizer'),
        ('user', 'User'),
    )
    user = models.OneToOneField('auth.User', on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='user')
    full_name = models.CharField(max_length=150, blank=True)
    created_date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.user.username} ({self.get_role_display()})'


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def ensure_user_profile(sender, instance, created, **kwargs):
    """Every user gets a profile. Superusers/staff default to 'admin' so
    the account you already use to log in keeps full Admin access without
    any manual migration step."""
    if created:
        default_role = 'admin' if (instance.is_superuser or instance.is_staff) else 'user'
        UserProfile.objects.get_or_create(user=instance, defaults={'role': default_role})
    else:
        UserProfile.objects.get_or_create(user=instance, defaults={
            'role': 'admin' if (instance.is_superuser or instance.is_staff) else 'user'
        })


class EventCategory(models.Model):
    name = models.CharField(max_length=255, unique=True)
    code = models.CharField(max_length=6, unique=True)
    image = models.ImageField(upload_to='event_category/')
    priority = models.IntegerField(unique=True)
    created_user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='created_user')
    updated_user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='updated_user')
    created_date = models.DateField(auto_now_add=True)
    updated_date = models.DateField(auto_now_add=True)
    status_choice = (
        ('disabled', 'Disabled'),
        ('active', 'Active'),
        ('deleted', 'Deleted'),
        ('blocked', 'Blocked'),
        ('completed', 'Completed'),
    )
    status = models.CharField(choices=status_choice, max_length=10)

    def __str__(self):
        return self.name
    
    def get_absolute_url(self):
        return reverse('event-category-list')

class JobCategory(models.Model):
    name = models.CharField(max_length=255, unique=True)

    def __str__(self):
        return self.name

class Event(models.Model):
    category = models.ForeignKey(EventCategory, on_delete=models.CASCADE)
    name = models.CharField(max_length=255, unique=True)
    uid = models.PositiveIntegerField(unique=True)
    description = RichTextUploadingField()
    job_category = models.ForeignKey(JobCategory, on_delete=models.CASCADE)
    select_scheduled_status = (
        ('yet to scheduled', 'Yet to Scheduled'),
        ('scheduled', 'Scheduled')
    )
    scheduled_status = models.CharField(max_length=25, choices=select_scheduled_status)
    venue = models.CharField(max_length=255)
    start_date = models.DateField()
    end_date = models.DateField()
    location = LocationField(blank=True, null=True)
    points = models.PositiveIntegerField()
    maximum_attende = models.PositiveIntegerField()
    created_user = models.ForeignKey('auth.User', on_delete=models.CASCADE, blank=True, null=True, related_name='event_created_user')
    updated_user = models.ForeignKey('auth.User', on_delete=models.CASCADE, blank=True, null=True, related_name='event_updated_user')
    created_date = models.DateField(auto_now_add=True)
    updated_date = models.DateField(auto_now_add=True)
    status_choice = (
        ('disabled', 'Disabled'),
        ('active', 'Active'),
        ('deleted', 'Deleted'),
        ('time out', 'Time Out'),
        ('completed', 'Completed'),
        ('cancel', 'Cancel'),
    )
    status = models.CharField(choices=status_choice, max_length=10)

    # ---- Organizer -> Admin approval workflow -----------------------------
    # Deliberately kept out of EventForm's field list (see forms.py) so an
    # Organizer can never set this on themselves through the edit form —
    # only the dedicated submit/approve/reject views (admin-gated) may.
    APPROVAL_STATUS_CHOICES = (
        ('draft', 'Draft'),
        ('pending', 'Pending Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    )
    approval_status = models.CharField(max_length=10, choices=APPROVAL_STATUS_CHOICES, default='draft')
    reviewed_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_events')
    reviewed_date = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.CharField(max_length=500, blank=True)

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('event-list')

    def created_updated(model, request):
        obj = model.objects.latest('pk')
        if obj.created_by is None:
            obj.created_by = request.user
        obj.updated_by = request.user
        obj.save()

    # ---- Lifecycle: computed dynamically from the date, not a stored
    # field that needs a scheduler to keep in sync. ------------------------
    @property
    def is_past_due(self):
        from django.utils import timezone
        return self.end_date < timezone.now().date()

    @property
    def effective_status(self):
        """The status that actually governs behavior — respects a manual
        cancel/disable/delete, otherwise auto-promotes to 'completed' once
        the event's end date has passed, regardless of what the stored
        `status` field says."""
        if self.status in ('cancel', 'deleted', 'disabled'):
            return self.status
        if self.is_past_due or self.status == 'completed':
            return 'completed'
        return self.status

    @property
    def is_completed(self):
        return self.effective_status == 'completed'

    @property
    def registration_locked(self):
        return self.effective_status in ('completed', 'cancel', 'deleted', 'disabled')

    @property
    def lifecycle_label(self):
        """The exact 4-word vocabulary requested: Upcoming / Ongoing /
        Completed / Cancelled — a separate, simpler badge from the raw
        `status` field (which also covers admin states like Disabled)."""
        from django.utils import timezone
        if self.status == 'cancel':
            return 'Cancelled'
        if self.effective_status == 'completed':
            return 'Completed'
        today = timezone.now().date()
        if self.start_date <= today <= self.end_date:
            return 'Ongoing'
        return 'Upcoming'

    # ---- Approval workflow helpers ----------------------------------------
    @property
    def is_approved(self):
        return self.approval_status == 'approved'

    @property
    def can_submit_for_approval(self):
        """Only a draft (never submitted) or a rejected (needs rework)
        event can be (re)submitted."""
        return self.approval_status in ('draft', 'rejected')

    @property
    def lifecycle_stage(self):
        """The requested top-level Planning -> Approval -> Execution ->
        Completion lifecycle, layered on top of `lifecycle_label` (which
        still gives the finer-grained Upcoming/Ongoing/Completed/Cancelled
        badge once an event is actually approved and live). Computed
        dynamically from approval_status + dates — no scheduler needed to
        keep it in sync."""
        if self.approval_status == 'draft':
            return 'Planning'
        if self.approval_status == 'pending':
            return 'Approval'
        if self.approval_status == 'rejected':
            return 'Rejected'
        # approved
        if self.status == 'cancel':
            return 'Cancelled'
        if self.effective_status == 'completed':
            return 'Completion'
        return 'Execution'

class EventImage(models.Model):
    event = models.OneToOneField(Event, on_delete=models.CASCADE)
    image = models.ImageField(upload_to='event_image/')


class EventAgenda(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE)
    session_name = models.CharField(max_length=120)
    speaker_name = models.CharField(max_length=120)
    start_time = models.TimeField()
    end_time = models.TimeField()
    venue_name = models.CharField(max_length=255)


class EventJobCategoryLinking(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE)
    job_category = models.ForeignKey(JobCategory, on_delete=models.CASCADE)
    status_choice = (
        ('disabled', 'Disabled'),
        ('active', 'Active'),
        ('deleted', 'Deleted'),
        ('blocked', 'Blocked'),
        ('completed', 'Completed'),
    )
    status = models.CharField(choices=status_choice, max_length=10)

    def __str__(self):
        return str(self.event)


class EventMember(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE)
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    attend_status_choice = (
        ('waiting', 'Waiting'),
        ('attending', 'Attending'),
        ('completed', 'Completed'),
        ('absent', 'Absent'),
        ('cancelled', 'Cancelled'),
    )
    attend_status = models.CharField(choices=attend_status_choice, max_length=10)
    created_user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='eventmember_created_user')
    updated_user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='eventmember_updated_user')
    created_date = models.DateField(auto_now_add=True)
    updated_date = models.DateField(auto_now_add=True)
    status_choice = (
        ('disabled', 'Disabled'),
        ('active', 'Active'),
        ('deleted', 'Deleted'),
        ('blocked', 'Blocked'),
        ('completed', 'Completed'),
    )
    status = models.CharField(choices=status_choice, max_length=10)


    class Meta:
        unique_together = ['event', 'user']

    def unique_error_message(self, model_class, unique_check):
        if model_class == EventMember and unique_check == ('event', 'user'):
            return ValidationError("This user is already registered for this event.", code='unique_together')
        return super().unique_error_message(model_class, unique_check)

    def __str__(self):
        return str(self.user)
    
    def get_absolute_url(self):
        return reverse('join-event-list')


class EventReminderLog(models.Model):
    """Idempotency ledger for the scheduled reminder job (Phase 2) — records
    exactly which (event, user, reminder_type) notification has already been
    sent, so re-running `send_event_reminders` any number of times never
    creates a duplicate Notification. Deliberately a separate lightweight
    tracking table, not a second notification system: the actual
    user-visible message still always goes through the existing
    Notification model / notify() helper."""
    REMINDER_TYPE_CHOICES = (
        ('reminder_24h', '24 Hour Reminder'),
        ('starts_today', 'Starts Today'),
        ('event_started', 'Event Started'),
        ('event_completed', 'Event Completed'),
    )
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='reminder_logs')
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='event_reminder_logs')
    reminder_type = models.CharField(max_length=20, choices=REMINDER_TYPE_CHOICES)
    sent_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['event', 'user', 'reminder_type']

    def __str__(self):
        return f'{self.get_reminder_type_display()} \u2192 {self.user} ({self.event})'


class EventUserWishList(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE)
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    created_user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='eventwishlist_created_user')
    updated_user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='eventwishlist_updated_user')
    created_date = models.DateField(auto_now_add=True)
    updated_date = models.DateField(auto_now_add=True)
    status_choice = (
        ('disabled', 'Disabled'),
        ('active', 'Active'),
        ('deleted', 'Deleted'),
        ('blocked', 'Blocked'),
        ('completed', 'Completed'),
    )
    status = models.CharField(choices=status_choice, max_length=10)


    class Meta:
        unique_together = ['event', 'user']

    def __str__(self):
        return str(self.event)
    
    def get_absolute_url(self):
        return reverse('event-wish-list')


class UserCoin(models.Model):
    user = models.OneToOneField('auth.User', on_delete=models.CASCADE)
    CHOICE_GAIN_TYPE = (
        ('event', 'Event'),
        ('others', 'Others'),
    )
    gain_type = models.CharField(max_length=6, choices=CHOICE_GAIN_TYPE)
    gain_coin = models.PositiveIntegerField()
    created_user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='usercoin_created_user')
    updated_user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='usercoin_updated_user')
    created_date = models.DateField(auto_now_add=True)
    updated_date = models.DateField(auto_now_add=True)
    status_choice = (
        ('disabled', 'Disabled'),
        ('active', 'Active'),
        ('deleted', 'Deleted'),
        ('blocked', 'Blocked'),
        ('completed', 'Completed'),
    )
    status = models.CharField(choices=status_choice, max_length=10)

    def __str__(self):
        return str(self.user)
    
    def get_absolute_url(self):
        return reverse('user-mark')


class Notification(models.Model):
    """Real, app-generated notifications — created at the point an action
    actually happens (register, cancel, wishlist, event lifecycle changes,
    community requests) rather than being placeholder content."""
    TYPE_CHOICES = (
        ('registration_success', 'Event Registration Successful'),
        ('registration_cancelled', 'Event Registration Cancelled'),
        ('wishlist_added', 'Event Added to Wishlist'),
        ('wishlist_removed', 'Event Removed from Wishlist'),
        ('event_reminder', 'Upcoming Event Reminder'),
        ('event_starts_today', 'Event Starts Today'),
        ('event_completed', 'Event Completed'),
        ('event_updated', 'Event Updated'),
        ('event_cancelled', 'Event Cancelled'),
        ('event_submitted', 'Event Submitted for Approval'),
        ('event_approved', 'Event Approved'),
        ('event_rejected', 'Event Rejected'),
        ('event_started', 'Event Started'),
        ('expense_submitted', 'Expense Submitted for Approval'),
        ('expense_approved', 'Expense Approved'),
        ('expense_rejected', 'Expense Rejected'),
        ('sponsorship_confirmed', 'Sponsorship Confirmed'),
        ('sponsorship_rejected', 'Sponsorship Rejected'),
        ('community_response', 'Organizer Accepted/Rejected Request'),
        ('community_request', 'New Community Request'),
        ('interest_match', 'New Event Matching Your Interests'),
        ('account_update', 'Account Updated'),
    )
    ICONS = {
        'registration_success': 'fa-calendar-check',
        'registration_cancelled': 'fa-calendar-times',
        'wishlist_added': 'fa-heart',
        'wishlist_removed': 'fa-heart-broken',
        'event_reminder': 'fa-bell',
        'event_starts_today': 'fa-hourglass-start',
        'event_completed': 'fa-check-circle',
        'event_updated': 'fa-edit',
        'event_cancelled': 'fa-ban',
        'event_submitted': 'fa-paper-plane',
        'event_approved': 'fa-check-double',
        'event_rejected': 'fa-times-circle',
        'event_started': 'fa-play-circle',
        'expense_submitted': 'fa-file-invoice-dollar',
        'expense_approved': 'fa-check-double',
        'expense_rejected': 'fa-times-circle',
        'sponsorship_confirmed': 'fa-handshake',
        'sponsorship_rejected': 'fa-times-circle',
        'community_response': 'fa-user-friends',
        'community_request': 'fa-user-plus',
        'interest_match': 'fa-star',
        'account_update': 'fa-user-cog',
    }

    user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='notifications')
    notif_type = models.CharField(max_length=30, choices=TYPE_CHOICES)
    title = models.CharField(max_length=150)
    description = models.CharField(max_length=255, blank=True)
    link = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False)
    created_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_date']

    def __str__(self):
        return f'{self.title} \u2192 {self.user}'

    @property
    def icon(self):
        return self.ICONS.get(self.notif_type, 'fa-bell')


class ConnectionRequest(models.Model):
    """Community/Connections inbox. Kept intentionally as a real, persisted
    request/response record without granting any actual permissions on
    accept — accepting only flips status and notifies the sender."""
    TYPE_CHOICES = (
        ('community_join', 'Community Join Request'),
        ('organizer_invite', 'Organizer Invitation'),
        ('event_collaboration', 'Event Collaboration Request'),
        ('team_invite', 'Team Invitation'),
        ('community_message', 'Community Message'),
        ('networking_suggestion', 'Networking Suggestion'),
        ('volunteer_access', 'Volunteer Access Request'),
    )
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('rejected', 'Rejected'),
    )
    from_user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='connections_sent')
    to_user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='connections_received')
    request_type = models.CharField(max_length=30, choices=TYPE_CHOICES)
    related_event = models.ForeignKey('Event', on_delete=models.CASCADE, null=True, blank=True)
    message = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    created_date = models.DateTimeField(auto_now_add=True)
    responded_date = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_date']

    def __str__(self):
        return f'{self.get_request_type_display()}: {self.from_user} \u2192 {self.to_user} ({self.status})'


class UserPreference(models.Model):
    """Persisted UI customization — theme, accent, density, sidebar state,
    and dashboard widget visibility/order. One row per user."""
    THEME_CHOICES = (('light', 'Light'), ('dark', 'Dark'), ('system', 'System'))
    ACCENT_CHOICES = (
        ('orange', 'Orange'), ('blue', 'Blue'), ('purple', 'Purple'),
        ('green', 'Green'), ('red', 'Red'), ('teal', 'Teal'), ('dark', 'Dark'),
    )
    DENSITY_CHOICES = (('comfortable', 'Comfortable'), ('compact', 'Compact'))

    user = models.OneToOneField('auth.User', on_delete=models.CASCADE, related_name='preference')
    theme = models.CharField(max_length=10, choices=THEME_CHOICES, default='light')
    accent = models.CharField(max_length=10, choices=ACCENT_CHOICES, default='orange')
    density = models.CharField(max_length=15, choices=DENSITY_CHOICES, default='comfortable')
    sidebar_collapsed = models.BooleanField(default=False)
    # Comma-separated widget keys. Empty = "use the role default order/set".
    widget_order = models.CharField(max_length=255, blank=True)
    hidden_widgets = models.CharField(max_length=255, blank=True)

    # Fine-grained style toggles (AdminLTE-customizer equivalents). Each
    # name matches the effect it turns ON, all default False = default look.
    no_navbar_border = models.BooleanField(default=False)
    body_small_text = models.BooleanField(default=False)
    navbar_small_text = models.BooleanField(default=False)
    sidebar_small_text = models.BooleanField(default=False)
    footer_small_text = models.BooleanField(default=False)
    sidebar_flat = models.BooleanField(default=False)
    sidebar_legacy = models.BooleanField(default=False)
    sidebar_compact = models.BooleanField(default=False)
    sidebar_child_indent = models.BooleanField(default=False)
    sidebar_hover_expand = models.BooleanField(default=False)
    brand_small_text = models.BooleanField(default=False)

    def __str__(self):
        return f'Preferences for {self.user}'

    def hidden_set(self):
        return set(filter(None, self.hidden_widgets.split(',')))

    def order_list(self):
        return [w for w in self.widget_order.split(',') if w]


class Ticket(models.Model):
    """One ticket per approved registration. Generated automatically when
    an Organizer/Admin approves an EventMember (attend_status -> attending).
    The QR payload/token scheme here is intentionally simple (see
    events/ticketing.py) so it can be swapped for real signed/crypto tokens
    without touching this model."""
    STATUS_CHOICES = (
        ("active", "Active"),
        ("used", "Used"),
        ("void", "Void"),
    )

    ticket_uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    ticket_id = models.CharField(max_length=20, unique=True, editable=False)
    registration = models.OneToOneField("EventMember", on_delete=models.CASCADE, related_name="ticket")
    event = models.ForeignKey("Event", on_delete=models.CASCADE, related_name="tickets")
    user = models.ForeignKey("auth.User", on_delete=models.CASCADE, related_name="tickets")
    token = models.CharField(max_length=64, unique=True, editable=False)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="active")
    checked_in = models.BooleanField(default=False)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    checked_in_by = models.ForeignKey("auth.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="tickets_checked_in")
    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-generated_at"]

    def __str__(self):
        return f"{self.ticket_id} — {self.user}"

    def save(self, *args, **kwargs):
        if not self.ticket_id:
            self.ticket_id = f"TCK-{str(self.ticket_uuid)[:8].upper()}"
        super().save(*args, **kwargs)

    @property
    def display_status(self):
        """Matches the exact status vocabulary requested for My Tickets:
        Pending / Approved / Checked In / Completed / Cancelled."""
        attend = self.registration.attend_status
        if attend == "cancelled":
            return "Cancelled"
        if attend == "completed":
            return "Completed"
        if attend == "waiting":
            return "Pending"
        if self.checked_in:
            return "Checked In"
        return "Approved"


# ---------------------------------------------------------------------------
# Phase 3 — Budget / Expense / Sponsorship Management.
#
# Currency: INR (₹) — the project has no existing currency configuration,
# so this introduces one consistently across the three models below.
#
# This is real event finance, deliberately separate from UserCoin (the
# gamification/reward-points system above) — no shared code, no shared
# tables, nothing in common besides both involving numbers.
# ---------------------------------------------------------------------------

from decimal import Decimal


class EventBudget(models.Model):
    """One allocated-budget envelope per Event. Only Admin can create/edit
    this (see finance_views.py) — Organizers can view it but not set it.
    Planned/Actual expenses, confirmed sponsorship revenue, remaining
    budget, and net balance are all computed live from Expense/Sponsorship
    records (never stored) so they can never drift out of sync."""
    event = models.OneToOneField(Event, on_delete=models.CASCADE, related_name='budget')
    allocated_budget = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    notes = models.CharField(max_length=500, blank=True)
    created_user = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, related_name='budgets_created')
    updated_user = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, related_name='budgets_updated')
    created_date = models.DateTimeField(auto_now_add=True)
    updated_date = models.DateTimeField(auto_now=True)

    # Utilization thresholds for the budget-warning banner (percentage of
    # allocated_budget consumed by approved expenses).
    WARNING_THRESHOLD = 90
    EXCEEDED_THRESHOLD = 100

    def __str__(self):
        return f'Budget for {self.event}'

    @property
    def planned_expenses(self):
        """Everything proposed so far that hasn't been explicitly rejected
        or cancelled — i.e. pending + approved. Represents the total the
        event is 'planning' to spend if every pending request goes through."""
        total = self.event.expenses.exclude(approval_status='rejected').exclude(payment_status='cancelled').aggregate(t=models.Sum('amount'))['t']
        return total or Decimal('0.00')

    @property
    def actual_expenses(self):
        """Only Admin-approved expenses count as real expenditure — matches
        the spec's worked example directly (Approved Expenses figure)."""
        total = self.event.expenses.filter(approval_status='approved').aggregate(t=models.Sum('amount'))['t']
        return total or Decimal('0.00')

    @property
    def confirmed_sponsorship_revenue(self):
        """Only 'confirmed' sponsorships count as revenue — Prospect,
        Pending, Rejected, and Cancelled never contribute."""
        total = self.event.sponsorships.filter(status='confirmed').aggregate(t=models.Sum('amount'))['t']
        return total or Decimal('0.00')

    @property
    def remaining_budget(self):
        """How much of the originally allocated pool is left to spend."""
        return self.allocated_budget - self.actual_expenses

    @property
    def net_balance(self):
        """Overall financial position: everything available (allocation +
        confirmed sponsorship income) minus what's actually been spent."""
        return (self.allocated_budget + self.confirmed_sponsorship_revenue) - self.actual_expenses

    @property
    def utilization_percent(self):
        """Approved expenses as a % of the allocated budget. 0 when no
        budget has been allocated yet, to avoid a divide-by-zero."""
        if not self.allocated_budget:
            return Decimal('0.00')
        return (self.actual_expenses / self.allocated_budget) * 100

    @property
    def is_over_budget(self):
        return self.utilization_percent >= self.EXCEEDED_THRESHOLD

    @property
    def is_near_budget(self):
        return self.WARNING_THRESHOLD <= self.utilization_percent < self.EXCEEDED_THRESHOLD


class Expense(models.Model):
    """An expense line item for an Event, going through its own
    Organizer -> Admin approval workflow — intentionally mirroring the
    Event approval workflow (Event.approval_status/reviewed_by/
    reviewed_date/rejection_reason) for consistency, but a fully separate
    field set/workflow per the spec (kept independent of Event approval
    and of Registration approval)."""
    CATEGORY_CHOICES = (
        ('venue', 'Venue'),
        ('food', 'Food & Catering'),
        ('equipment', 'Equipment'),
        ('marketing', 'Marketing'),
        ('transportation', 'Transportation'),
        ('staff', 'Staff'),
        ('decorations', 'Decorations'),
        ('technology', 'Technology'),
        ('printing', 'Printing'),
        ('other', 'Other'),
    )
    PAYMENT_STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('paid', 'Paid'),
        ('cancelled', 'Cancelled'),
    )
    APPROVAL_STATUS_CHOICES = (
        ('pending', 'Pending Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    )

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='expenses')
    name = models.CharField(max_length=200)
    description = models.CharField(max_length=1000, blank=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='other')
    # Free-text category label used only when category == 'other' — lets
    # the system support additional categories beyond the fixed list
    # without a migration for every new one, as the spec allows.
    category_other = models.CharField(max_length=100, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    date = models.DateField()
    payee_name = models.CharField(max_length=200, help_text='Vendor / payee — plain text for now.')
    payment_status = models.CharField(max_length=10, choices=PAYMENT_STATUS_CHOICES, default='pending')

    # Deliberately excluded from ExpenseForm (see finance_forms.py) so an
    # Organizer can never set these on themselves — only the dedicated
    # approve/reject views (admin-gated) may.
    approval_status = models.CharField(max_length=10, choices=APPROVAL_STATUS_CHOICES, default='pending')
    reviewed_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_expenses')
    reviewed_date = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.CharField(max_length=500, blank=True)

    notes = models.CharField(max_length=1000, blank=True)
    created_user = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, related_name='expenses_created')
    updated_user = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, related_name='expenses_updated')
    created_date = models.DateTimeField(auto_now_add=True)
    updated_date = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date', '-id']

    def __str__(self):
        return f'{self.name} (\u20b9{self.amount}) \u2014 {self.event}'

    @property
    def category_label(self):
        return self.category_other if self.category == 'other' and self.category_other else self.get_category_display()

    @property
    def can_be_edited_by_organizer(self):
        """An Organizer can edit/resubmit only while it hasn't been
        Admin-approved yet — once approved, changing it silently would
        bypass the review that already happened, so only Admin can touch
        it after that point."""
        return self.approval_status in ('pending', 'rejected')


class Sponsorship(models.Model):
    """A sponsor record for an Event. No separate Admin approval workflow
    (unlike Expense) — the Organizer/Admin who owns the record moves its
    status through the pipeline directly (Prospect -> Pending -> Confirmed,
    or Rejected/Cancelled at any point)."""
    STATUS_CHOICES = (
        ('prospect', 'Prospect'),
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
    )

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='sponsorships')
    sponsor_name = models.CharField(max_length=200)
    contact_person = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    sponsorship_type = models.CharField(max_length=100, blank=True, help_text="e.g. Gold, Silver, Platinum, In-Kind")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='prospect')
    notes = models.CharField(max_length=1000, blank=True)
    created_user = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, related_name='sponsorships_created')
    updated_user = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, related_name='sponsorships_updated')
    created_date = models.DateTimeField(auto_now_add=True)
    updated_date = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_date']

    def __str__(self):
        return f'{self.sponsor_name} (\u20b9{self.amount}) \u2014 {self.event}'

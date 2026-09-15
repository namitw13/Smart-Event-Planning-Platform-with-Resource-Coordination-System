from django.views.generic import (
    ListView,
    CreateView,
    UpdateView,
    DetailView,
    DeleteView,
    View,
)
from django.urls import reverse_lazy
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.utils import timezone
from django.db.models import Q

from .models import (
    EventCategory,
    Event,
    JobCategory,
    EventJobCategoryLinking,
    EventMember,
    EventUserWishList,
    UserCoin,
    EventImage,
    Notification,
    ConnectionRequest,
    UserPreference,
    UserProfile,
)
from .forms import EventForm, EventImageForm, EventCreateMultiForm
from .permissions import get_role, is_admin, is_organizer
from .mixins import RoleRequiredMixin, EventOwnerRequiredMixin, EventNotCompletedMixin, role_required, safe_redirect
from .notify import notify, notify_event_members, notify_interested_users, notify_admins
from .reminders import send_completion_notifications
from .ticketing import create_ticket_for_registration


# ---------------------------------------------------------------------------
# Event categories — Admin only (Organizers/Users never manage categories)
# ---------------------------------------------------------------------------

class EventCategoryListView(LoginRequiredMixin, RoleRequiredMixin, ListView):
    login_url = 'login'
    allowed_roles = ['admin']
    model = EventCategory
    template_name = 'events/event_category.html'
    context_object_name = 'event_category'


class EventCategoryCreateView(LoginRequiredMixin, RoleRequiredMixin, CreateView):
    login_url = 'login'
    allowed_roles = ['admin']
    model = EventCategory
    fields = ['name', 'code', 'image', 'priority', 'status']
    template_name = 'events/create_event_category.html'

    def form_valid(self, form):
        form.instance.created_user = self.request.user
        form.instance.updated_user = self.request.user
        return super().form_valid(form)


class EventCategoryUpdateView(LoginRequiredMixin, RoleRequiredMixin, UpdateView):
    login_url = 'login'
    allowed_roles = ['admin']
    model = EventCategory
    fields = ['name', 'code', 'image', 'priority', 'status']
    template_name = 'events/edit_event_category.html'


class EventCategoryDeleteView(LoginRequiredMixin, RoleRequiredMixin, DeleteView):
    login_url = 'login'
    allowed_roles = ['admin']
    model = EventCategory
    template_name = 'events/event_category_delete.html'
    success_url = reverse_lazy('event-category-list')


# ---------------------------------------------------------------------------
# Job categories — Admin only. Previously only manageable via Django admin;
# this gives it the same in-app CRUD pattern as Event categories so
# "New event" always has options in that dropdown.
# ---------------------------------------------------------------------------

class JobCategoryListView(LoginRequiredMixin, RoleRequiredMixin, ListView):
    login_url = 'login'
    allowed_roles = ['admin']
    model = JobCategory
    template_name = 'events/job_category_list.html'
    context_object_name = 'job_category'


class JobCategoryCreateView(LoginRequiredMixin, RoleRequiredMixin, CreateView):
    login_url = 'login'
    allowed_roles = ['admin']
    model = JobCategory
    fields = ['name']
    template_name = 'events/create_job_category.html'
    success_url = reverse_lazy('job-category-list')


class JobCategoryUpdateView(LoginRequiredMixin, RoleRequiredMixin, UpdateView):
    login_url = 'login'
    allowed_roles = ['admin']
    model = JobCategory
    fields = ['name']
    template_name = 'events/edit_job_category.html'
    success_url = reverse_lazy('job-category-list')


class JobCategoryDeleteView(LoginRequiredMixin, RoleRequiredMixin, DeleteView):
    login_url = 'login'
    allowed_roles = ['admin']
    model = JobCategory
    template_name = 'events/job_category_delete.html'
    success_url = reverse_lazy('job-category-list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # job_category is a CASCADE FK on Event, so deleting this row would
        # delete every event using it too — surface that before they confirm.
        context['linked_event_count'] = Event.objects.filter(job_category=self.object).count()
        return context


# ---------------------------------------------------------------------------
# Events — Admin + Organizer can create; edit/delete restricted to the
# event's owner (Admin bypasses ownership); everyone can view details.
# ---------------------------------------------------------------------------

class EventCreateView(LoginRequiredMixin, RoleRequiredMixin, CreateView):
    login_url = 'login'
    allowed_roles = ['admin', 'organizer']
    form_class = EventCreateMultiForm
    template_name = 'events/create_event.html'
    success_url = reverse_lazy('event-list')

    def form_valid(self, form):
        # created_user was never being set here before — needed now so
        # ownership enforcement (Organizer can only edit their own events)
        # has something to check against.
        form['event'].instance.created_user = self.request.user
        form['event'].instance.updated_user = self.request.user

        # ---- Approval workflow -------------------------------------------
        # Admin-created events are self-authoritative (skip Planning/
        # Approval, go straight live). Organizer-created events start in
        # Planning (draft) unless they explicitly hit "Submit for approval",
        # in which case they go straight to the Approval stage.
        if is_admin(self.request.user):
            form['event'].instance.approval_status = 'approved'
            form['event'].instance.reviewed_by = self.request.user
            form['event'].instance.reviewed_date = timezone.now()
        else:
            submit_now = self.request.POST.get('submit_action') == 'submit'
            form['event'].instance.approval_status = 'pending' if submit_now else 'draft'

        evt = form['event'].save()
        event_image = form['event_image'].save(commit=False)
        event_image.event = evt
        event_image.save()

        if evt.approval_status == 'approved':
            notify_interested_users(evt)
        elif evt.approval_status == 'pending':
            notify_admins(
                'event_submitted', f'"{evt.name}" submitted for approval',
                f'{self.request.user.username} submitted a new event for review.',
                link=f'/events/detail/{evt.pk}',
            )
            messages.success(self.request, f'"{evt.name}" was submitted for admin approval.')
        else:
            messages.info(self.request, f'"{evt.name}" was saved as a draft. Submit it for approval when you\u2019re ready.')

        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context['ctg'] = EventCategory.objects.all()
        return context

    def get_success_url(self):
        return reverse_lazy('my-events') if is_organizer(self.request.user) else reverse_lazy('event-list')


def _is_completed_q():
    """Q object matching Event.effective_status == 'completed' at the
    database level: not in a manual cancel/deleted/disabled state, and
    either explicitly marked completed or past its end_date. Kept as one
    definition so 'what counts as completed' can never drift between the
    places that need to filter on it (My Events, All Events, Completed
    Events all use this exact same rule)."""
    from django.utils import timezone
    today = timezone.now().date()
    not_manually_locked = ~Q(status__in=['cancel', 'deleted', 'disabled'])
    return not_manually_locked & (Q(status='completed') | Q(end_date__lt=today))


def exclude_completed(qs):
    return qs.exclude(_is_completed_q())


class EventListView(LoginRequiredMixin, RoleRequiredMixin, ListView):
    """Full management list — active/upcoming/ongoing events, with
    edit/delete. Admin only; Organizers use 'My Events' (their own),
    Users use 'Browse Events' (read-only, with Register/Wishlist).
    Completed events are deliberately excluded here — they live in their
    own 'Completed Events' section (CompleteEventList) instead, so an
    event never has to be found in two different management lists."""
    login_url = 'login'
    allowed_roles = ['admin']
    model = Event
    template_name = 'events/event_list.html'
    context_object_name = 'events'

    def get_queryset(self):
        return exclude_completed(Event.objects.all()).order_by('-id')


class MyEventListView(LoginRequiredMixin, RoleRequiredMixin, ListView):
    login_url = 'login'
    allowed_roles = ['organizer']
    model = Event
    template_name = 'events/my_events.html'
    context_object_name = 'events'

    def get_queryset(self):
        qs = Event.objects.filter(created_user=self.request.user)
        return exclude_completed(qs).order_by('-id')


class BrowseEventListView(LoginRequiredMixin, ListView):
    """Read-only event catalogue available to every role. Supports an
    optional ?q= search term, and an optional ?past=1 to view concluded
    events separately (read-only, no Register action)."""
    login_url = 'login'
    model = Event
    template_name = 'events/browse_events.html'
    context_object_name = 'events'

    def get_queryset(self):
        from django.utils import timezone
        today = timezone.now().date()
        # Only Approved events are ever visible to Users — anything still
        # in Planning/Approval, or Rejected, stays invisible here.
        qs = Event.objects.filter(approval_status='approved').exclude(status__in=['deleted', 'disabled']).order_by('-id')
        if self.request.GET.get('past'):
            qs = qs.filter(Q(end_date__lt=today) | Q(status='completed'))
        else:
            qs = qs.exclude(Q(end_date__lt=today) | Q(status__in=['completed', 'cancel']))
        q = self.request.GET.get('q')
        if q:
            qs = qs.filter(name__icontains=q)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['query'] = self.request.GET.get('q', '')
        context['showing_past'] = bool(self.request.GET.get('past'))
        context['wishlisted_ids'] = set(
            EventUserWishList.objects.filter(user=self.request.user).values_list('event_id', flat=True)
        )
        context['registered_ids'] = set(
            EventMember.objects.filter(user=self.request.user)
            .exclude(attend_status='cancelled')
            .values_list('event_id', flat=True)
        )
        return context


class EventUpdateView(LoginRequiredMixin, RoleRequiredMixin, EventOwnerRequiredMixin, EventNotCompletedMixin, UpdateView):
    login_url = 'login'
    allowed_roles = ['admin', 'organizer']
    model = Event
    form_class = EventForm
    template_name = 'events/edit_event.html'

    def form_valid(self, form):
        form.instance.updated_user = self.request.user
        response = super().form_valid(form)
        notify_event_members(
            self.object, 'event_updated', f'"{self.object.name}" was updated',
            'The organizer changed details for an event you\u2019re registered for.',
            link=f'/events/detail/{self.object.pk}', exclude_user=self.request.user,
        )
        return response

    def get_success_url(self):
        return reverse_lazy('my-events') if is_organizer(self.request.user) else reverse_lazy('event-list')


class EventDetailView(LoginRequiredMixin, DetailView):
    """Every role can view a single event's detail page — Users see
    Register/Wishlist actions there, Organizer/Admin see manage actions."""
    login_url = 'login'
    model = Event
    template_name = 'events/event_detail.html'
    context_object_name = 'event'

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        # A plain User should never be able to view an event that hasn't
        # cleared Admin approval, even by guessing/typing the URL directly —
        # Browse Events already excludes it from the list, this closes the
        # direct-link gap.
        if get_role(self.request.user) == 'user' and not obj.is_approved:
            raise Http404("This event isn't available.")
        return obj

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['is_wishlisted'] = EventUserWishList.objects.filter(
            event=self.object, user=self.request.user
        ).exists()
        context['registration'] = EventMember.objects.filter(
            event=self.object, user=self.request.user
        ).exclude(attend_status='cancelled').first()
        context['can_manage'] = is_admin(self.request.user) or self.object.created_user_id == self.request.user.id
        return context


class EventDeleteView(LoginRequiredMixin, RoleRequiredMixin, EventOwnerRequiredMixin, EventNotCompletedMixin, DeleteView):
    login_url = 'login'
    allowed_roles = ['admin', 'organizer']
    model = Event
    template_name = 'events/delete_event.html'

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        notify_event_members(
            self.object, 'event_cancelled', f'"{self.object.name}" was cancelled',
            'This event was removed by its organizer.',
        )
        return super().delete(request, *args, **kwargs)

    def get_success_url(self):
        return reverse_lazy('my-events') if is_organizer(self.request.user) else reverse_lazy('event-list')


class UpdateEventStatusView(LoginRequiredMixin, RoleRequiredMixin, EventOwnerRequiredMixin, EventNotCompletedMixin, UpdateView):
    login_url = 'login'
    allowed_roles = ['admin', 'organizer']
    model = Event
    fields = ['status']
    template_name = 'events/update_event_status.html'

    def form_valid(self, form):
        response = super().form_valid(form)
        status = self.object.status
        if status == 'completed':
            send_completion_notifications(self.object)
        elif status in ('cancel', 'disabled', 'deleted', 'time out'):
            notify_event_members(
                self.object, 'event_cancelled', f'"{self.object.name}" was cancelled',
                'The organizer changed this event\u2019s status to cancelled.',
                link=f'/events/detail/{self.object.pk}',
            )
        return response

    def get_success_url(self):
        return reverse_lazy('my-events') if is_organizer(self.request.user) else reverse_lazy('event-list')


# ---------------------------------------------------------------------------
# Event lifecycle: Organizer -> Admin approval workflow.
# Planning (draft) -> Approval (pending) -> Execution -> Completion, layered
# on top of the existing Upcoming/Ongoing/Completed/Cancelled execution-
# phase status above. Nothing here needs a scheduler: an event's stage is
# always computed live from approval_status + dates (see Event.lifecycle_stage).
# ---------------------------------------------------------------------------

@role_required('admin', 'organizer')
def submit_event_for_approval(request, pk):
    event = get_object_or_404(Event, pk=pk)
    if not (is_admin(request.user) or event.created_user_id == request.user.id):
        raise PermissionDenied("You can only submit events you created.")
    if request.method == 'POST':
        if not event.can_submit_for_approval:
            messages.info(request, f'"{event.name}" is already {event.get_approval_status_display().lower()}.')
        else:
            event.approval_status = 'pending'
            event.reviewed_by = None
            event.reviewed_date = None
            event.rejection_reason = ''
            event.updated_user = request.user
            event.save()
            messages.success(request, f'"{event.name}" was submitted for admin approval.')
            notify_admins(
                'event_submitted', f'"{event.name}" submitted for approval',
                f'{request.user.username} submitted this event for review.',
                link=f'/events/detail/{event.pk}',
            )
    return safe_redirect(request, fallback='my-events')


@role_required('admin')
def approve_event(request, pk):
    event = get_object_or_404(Event, pk=pk)
    if request.method == 'POST':
        if event.approval_status != 'pending':
            messages.info(request, f'"{event.name}" isn\u2019t awaiting approval.')
        else:
            event.approval_status = 'approved'
            event.reviewed_by = request.user
            event.reviewed_date = timezone.now()
            event.rejection_reason = ''
            event.save()
            messages.success(request, f'Approved "{event.name}" \u2014 it\u2019s now live.')
            notify(
                event.created_user, 'event_approved', f'"{event.name}" was approved',
                'Your event has moved to Execution and is now open for registration.',
                link=f'/events/detail/{event.pk}',
            )
            notify_interested_users(event)
    return safe_redirect(request, fallback='pending-approvals')


@role_required('admin')
def reject_event(request, pk):
    event = get_object_or_404(Event, pk=pk)
    if request.method == 'POST':
        if event.approval_status != 'pending':
            messages.info(request, f'"{event.name}" isn\u2019t awaiting approval.')
        else:
            reason = request.POST.get('reason', '').strip() or 'No reason provided.'
            event.approval_status = 'rejected'
            event.reviewed_by = request.user
            event.reviewed_date = timezone.now()
            event.rejection_reason = reason
            event.save()
            messages.success(request, f'Rejected "{event.name}".')
            notify(
                event.created_user, 'event_rejected', f'"{event.name}" was rejected',
                reason, link=f'/events/detail/{event.pk}',
            )
    return safe_redirect(request, fallback='pending-approvals')


class PendingApprovalListView(LoginRequiredMixin, RoleRequiredMixin, ListView):
    """Admin's queue of Organizer-submitted events awaiting a decision."""
    login_url = 'login'
    allowed_roles = ['admin']
    model = Event
    template_name = 'events/pending_approvals.html'
    context_object_name = 'events'

    def get_queryset(self):
        return Event.objects.filter(approval_status='pending').select_related('category', 'created_user').order_by('created_date')


# ---------------------------------------------------------------------------
# Self-service actions for the User role: register / cancel / wishlist.
# Reuses the existing EventMember / EventUserWishList models — no parallel
# data structures.
# ---------------------------------------------------------------------------

@login_required(login_url='login')
def register_event(request, pk):
    event = get_object_or_404(Event, pk=pk)
    if request.method == 'POST':
        if not event.is_approved:
            messages.error(request, 'This event is still awaiting admin approval and isn\u2019t open for registration yet.')
            return safe_redirect(request)
        if event.registration_locked:
            messages.error(request, 'This event has already concluded. Registration is closed.')
            return safe_redirect(request)
        member, created = EventMember.objects.get_or_create(
            event=event, user=request.user,
            defaults=dict(attend_status='waiting', status='active',
                          created_user=request.user, updated_user=request.user),
        )
        if created:
            messages.success(request, f'You\u2019re registered for "{event.name}".')
            notify(request.user, 'registration_success', f'Registered for "{event.name}"',
                   f'{event.start_date} \u00b7 {event.venue}', link=f'/events/detail/{event.pk}')
        elif member.attend_status == 'cancelled':
            member.attend_status = 'waiting'
            member.updated_user = request.user
            member.save()
            messages.success(request, f'You\u2019re registered for "{event.name}".')
            notify(request.user, 'registration_success', f'Registered for "{event.name}"',
                   f'{event.start_date} \u00b7 {event.venue}', link=f'/events/detail/{event.pk}')
        else:
            messages.info(request, f'You\u2019re already registered for "{event.name}".')
    return safe_redirect(request)


@login_required(login_url='login')
def cancel_registration(request, pk):
    event = get_object_or_404(Event, pk=pk)
    if request.method == 'POST':
        member = EventMember.objects.filter(event=event, user=request.user).first()
        if member:
            member.attend_status = 'cancelled'
            member.updated_user = request.user
            member.save()
            messages.success(request, f'Cancelled your registration for "{event.name}".')
            notify(request.user, 'registration_cancelled', f'Cancelled registration for "{event.name}"',
                   '', link=f'/events/detail/{event.pk}')
    return safe_redirect(request)


@login_required(login_url='login')
def toggle_wishlist(request, pk):
    event = get_object_or_404(Event, pk=pk)
    if request.method == 'POST':
        wish = EventUserWishList.objects.filter(event=event, user=request.user).first()
        if wish:
            wish.delete()
            messages.success(request, f'Removed "{event.name}" from your wishlist.')
            notify(request.user, 'wishlist_removed', f'Removed "{event.name}" from wishlist')
        elif event.registration_locked or not event.is_approved:
            messages.error(request, f'"{event.name}" is no longer available to wishlist.')
        else:
            EventUserWishList.objects.create(
                event=event, user=request.user, status='active',
                created_user=request.user, updated_user=request.user,
            )
            messages.success(request, f'Added "{event.name}" to your wishlist.')
            notify(request.user, 'wishlist_added', f'Added "{event.name}" to wishlist',
                   link=f'/events/detail/{event.pk}')
    return safe_redirect(request)


class MyRegistrationListView(LoginRequiredMixin, ListView):
    login_url = 'login'
    model = EventMember
    template_name = 'events/my_registrations.html'
    context_object_name = 'registrations'

    def get_queryset(self):
        return EventMember.objects.filter(user=self.request.user).select_related('event').order_by('-id')


class MyWishlistListView(LoginRequiredMixin, ListView):
    login_url = 'login'
    model = EventUserWishList
    template_name = 'events/my_wishlist.html'
    context_object_name = 'wishlist'

    def get_queryset(self):
        return EventUserWishList.objects.filter(user=self.request.user).select_related('event').order_by('-id')


# ---------------------------------------------------------------------------
# Roster / attendance management — Admin sees everything, Organizer sees
# only members/participants of events they created.
# ---------------------------------------------------------------------------

class AddEventMemberCreateView(LoginRequiredMixin, RoleRequiredMixin, CreateView):
    login_url = 'login'
    allowed_roles = ['admin', 'organizer']
    model = EventMember
    fields = ['event', 'user', 'attend_status', 'status']
    template_name = 'events/add_event_member.html'

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        if is_organizer(self.request.user):
            form.fields['event'].queryset = Event.objects.filter(created_user=self.request.user)
        return form

    def form_valid(self, form):
        if is_organizer(self.request.user) and form.instance.event.created_user_id != self.request.user.id:
            form.add_error('event', "You can only add members to events you created.")
            return self.form_invalid(form)
        if not form.instance.event.is_approved:
            form.add_error('event', "This event hasn't been approved yet \u2014 no registrations can be added until it is.")
            return self.form_invalid(form)
        if form.instance.event.registration_locked:
            form.add_error('event', f"This event has {form.instance.event.effective_status} \u2014 no new registrations are accepted.")
            return self.form_invalid(form)
        if EventMember.objects.filter(event=form.instance.event, user=form.instance.user).exists():
            form.add_error('user', "This user is already registered for this event.")
            return self.form_invalid(form)
        form.instance.created_user = self.request.user
        form.instance.updated_user = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('join-event-list')


class JoinEventListView(LoginRequiredMixin, RoleRequiredMixin, ListView):
    login_url = 'login'
    allowed_roles = ['admin', 'organizer']
    model = EventMember
    template_name = 'events/joinevent_list.html'
    context_object_name = 'eventmember'

    def get_queryset(self):
        qs = EventMember.objects.select_related('event', 'user').order_by('-id')
        if is_organizer(self.request.user):
            qs = qs.filter(event__created_user=self.request.user)
        return qs


@role_required('admin', 'organizer')
def approve_registration(request, pk):
    member = get_object_or_404(EventMember, pk=pk)
    if is_organizer(request.user) and member.event.created_user_id != request.user.id:
        raise PermissionDenied("You can only approve registrations for events you created.")
    if member.event.registration_locked:
        raise PermissionDenied(f"This event has {member.event.effective_status} \u2014 registrations can no longer be approved.")
    if request.method == 'POST':
        member.attend_status = 'attending'
        member.updated_user = request.user
        member.save()
        ticket = create_ticket_for_registration(member)
        notify(member.user, 'registration_success', f'Registration approved for "{member.event.name}"',
               'Your ticket is ready.', link=f'/events/tickets/{ticket.ticket_uuid}/')
        messages.success(request, f'Approved {member.user.username} for "{member.event.name}" \u2014 ticket generated.')
    return safe_redirect(request, fallback='join-event-list')


@role_required('admin', 'organizer')
def reject_registration(request, pk):
    member = get_object_or_404(EventMember, pk=pk)
    if is_organizer(request.user) and member.event.created_user_id != request.user.id:
        raise PermissionDenied("You can only reject registrations for events you created.")
    if member.event.registration_locked:
        raise PermissionDenied(f"This event has {member.event.effective_status} \u2014 registrations can no longer be modified.")
    if request.method == 'POST':
        member.attend_status = 'cancelled'
        member.updated_user = request.user
        member.save()
        notify(member.user, 'registration_cancelled', f'Registration rejected for "{member.event.name}"',
               'The organizer was unable to approve your registration.', link=f'/events/detail/{member.event.pk}')
        messages.success(request, f'Rejected {member.user.username} for "{member.event.name}".')
    return safe_redirect(request, fallback='join-event-list')


class RemoveEventMemberDeleteView(LoginRequiredMixin, RoleRequiredMixin, EventNotCompletedMixin, DeleteView):
    login_url = 'login'
    allowed_roles = ['admin', 'organizer']
    model = EventMember
    template_name = 'events/remove_event_member.html'
    success_url = reverse_lazy('join-event-list')

    def get_queryset(self):
        qs = super().get_queryset()
        if is_organizer(self.request.user):
            qs = qs.filter(event__created_user=self.request.user)
        return qs


# ---------------------------------------------------------------------------
# Admin-only reporting/management views (all-wishlists, coin ledger)
# ---------------------------------------------------------------------------

class EventUserWishListView(LoginRequiredMixin, RoleRequiredMixin, ListView):
    login_url = 'login'
    allowed_roles = ['admin']
    model = EventUserWishList
    template_name = 'events/event_user_wish_list.html'
    context_object_name = 'eventwish'


class AddEventUserWishListCreateView(LoginRequiredMixin, RoleRequiredMixin, CreateView):
    login_url = 'login'
    allowed_roles = ['admin']
    model = EventUserWishList
    fields = ['event', 'user', 'status']
    template_name = 'events/add_event_user_wish.html'

    def form_valid(self, form):
        form.instance.created_user = self.request.user
        form.instance.updated_user = self.request.user
        return super().form_valid(form)


class RemoveEventUserWishDeleteView(LoginRequiredMixin, RoleRequiredMixin, DeleteView):
    login_url = 'login'
    allowed_roles = ['admin']
    model = EventUserWishList
    template_name = 'events/remove_event_user_wish.html'
    success_url = reverse_lazy('event-wish-list')


class CompleteEventList(LoginRequiredMixin, RoleRequiredMixin, ListView):
    login_url = 'login'
    allowed_roles = ['admin', 'organizer']
    model = Event
    template_name = 'events/complete_event_list.html'
    context_object_name = 'events'

    def get_queryset(self):
        qs = Event.objects.filter(_is_completed_q()).filter(approval_status='approved')
        if is_organizer(self.request.user):
            qs = qs.filter(created_user=self.request.user)
        return qs.order_by('-end_date')


@role_required('admin')
def delete_completed_event(request, pk):
    """Only an Admin may permanently delete a Completed event — Organizers
    can view their own completed events' history but never delete them.
    Related records (registrations, tickets, wishlist entries, finance
    records) all CASCADE off Event already, so this is a single safe
    delete rather than a manual multi-table teardown; Notifications don't
    have a FK to Event (they store a plain link string) so they're
    unaffected and remain as history."""
    event = get_object_or_404(Event, pk=pk)
    if not event.is_completed:
        messages.error(request, f'"{event.name}" isn\u2019t a completed event.')
        return safe_redirect(request, fallback='complete-event')
    if request.method == 'POST':
        name = event.name
        event.delete()
        messages.success(request, f'Permanently deleted completed event "{name}".')
        return redirect('complete-event')
    return render(request, 'events/delete_completed_event.html', {'event': event})


class AbsenseUserList(LoginRequiredMixin, RoleRequiredMixin, ListView):
    login_url = 'login'
    allowed_roles = ['admin', 'organizer']
    model = EventMember
    template_name = 'events/absense_user_list.html'
    context_object_name = 'absenseuser'

    def get_queryset(self):
        qs = EventMember.objects.filter(attend_status='absent')
        if is_organizer(self.request.user):
            qs = qs.filter(event__created_user=self.request.user)
        return qs


class CompleteEventUserList(LoginRequiredMixin, RoleRequiredMixin, ListView):
    login_url = 'login'
    allowed_roles = ['admin', 'organizer']
    model = EventMember
    template_name = 'events/complete_event_user_list.html'
    context_object_name = 'completeuser'

    def get_queryset(self):
        qs = EventMember.objects.filter(attend_status='completed')
        if is_organizer(self.request.user):
            qs = qs.filter(event__created_user=self.request.user)
        return qs


class CreateUserMark(LoginRequiredMixin, RoleRequiredMixin, CreateView):
    login_url = 'login'
    allowed_roles = ['admin']
    model = UserCoin
    fields = ['user', 'gain_type', 'gain_coin', 'status']
    template_name = 'events/create_user_mark.html'

    def form_valid(self, form):
        form.instance.created_user = self.request.user
        form.instance.updated_user = self.request.user
        return super().form_valid(form)


class UserMarkList(LoginRequiredMixin, RoleRequiredMixin, ListView):
    login_url = 'login'
    allowed_roles = ['admin']
    model = UserCoin
    template_name = 'events/user_mark_list.html'
    context_object_name = 'usermark'


@role_required('admin', 'organizer')
def export_attendees_csv(request, event_pk):
    import csv
    from django.http import HttpResponse

    event = get_object_or_404(Event, pk=event_pk)
    if is_organizer(request.user) and event.created_user_id != request.user.id:
        raise PermissionDenied("You can only export attendees for events you created.")

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{event.name}-attendees.csv"'
    writer = csv.writer(response)
    writer.writerow(['Participant', 'Email', 'Registration status', 'Ticket ID', 'Checked in', 'Check-in time'])
    for member in EventMember.objects.filter(event=event).select_related('user').order_by('user__username'):
        ticket = getattr(member, 'ticket', None)
        writer.writerow([
            member.user.username,
            member.user.email,
            member.get_attend_status_display(),
            ticket.ticket_id if ticket else '',
            'Yes' if ticket and ticket.checked_in else 'No',
            ticket.checked_in_at.strftime('%Y-%m-%d %H:%M') if ticket and ticket.checked_in_at else '',
        ])
    return response


@role_required('admin')
def search_event_category(request):
    if request.method == 'POST':
       data = request.POST['search']
       event_category = EventCategory.objects.filter(name__icontains=data)
       context = {
           'event_category': event_category
       }
       return render(request, 'events/event_category.html', context)
    return render(request, 'events/event_category.html')

@role_required('admin')
def search_event(request):
    if request.method == 'POST':
       data = request.POST['search']
       events = Event.objects.filter(name__icontains=data)
       context = {
           'events': events
       }
       return render(request, 'events/event_list.html', context)
    return render(request, 'events/event_list.html')


# ---------------------------------------------------------------------------
# Notification Center
# ---------------------------------------------------------------------------

class NotificationListView(LoginRequiredMixin, ListView):
    login_url = 'login'
    model = Notification
    template_name = 'events/notification_list.html'
    context_object_name = 'notifications'
    paginate_by = 30

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)


@login_required(login_url='login')
def mark_notification_read(request, pk):
    notif = get_object_or_404(Notification, pk=pk, user=request.user)
    if request.method == 'POST':
        notif.is_read = True
        notif.save()
    return safe_redirect(request, fallback='notification-list')


@login_required(login_url='login')
def mark_all_notifications_read(request):
    if request.method == 'POST':
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        messages.success(request, 'All notifications marked as read.')
    return safe_redirect(request, fallback='notification-list')


@login_required(login_url='login')
def clear_notifications(request):
    if request.method == 'POST':
        Notification.objects.filter(user=request.user).delete()
        messages.success(request, 'Notifications cleared.')
    return safe_redirect(request, fallback='notification-list')


# ---------------------------------------------------------------------------
# Community / Connections — inbox only: accept/reject update status and
# notify the sender, no permissions are granted.
# ---------------------------------------------------------------------------

class CommunityListView(LoginRequiredMixin, ListView):
    login_url = 'login'
    model = ConnectionRequest
    template_name = 'events/community.html'
    context_object_name = 'received'

    def get_queryset(self):
        return ConnectionRequest.objects.filter(to_user=self.request.user).select_related('from_user', 'related_event')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['sent'] = ConnectionRequest.objects.filter(from_user=self.request.user).select_related('to_user', 'related_event')
        return context


@login_required(login_url='login')
def respond_to_request(request, pk, action):
    conn = get_object_or_404(ConnectionRequest, pk=pk, to_user=request.user)
    if request.method == 'POST' and conn.status == 'pending' and action in ('accept', 'reject'):
        conn.status = 'accepted' if action == 'accept' else 'rejected'
        conn.responded_date = timezone.now()
        conn.save()
        notify(
            conn.from_user, 'community_response',
            f'Your {conn.get_request_type_display().lower()} was {conn.status}',
            f'{request.user.username} {conn.status} your request.' + (f' ({conn.related_event})' if conn.related_event else ''),
            link='/events/community/',
        )
        messages.success(request, f'Request {conn.status}.')
    return safe_redirect(request, fallback='community')


@role_required('admin', 'organizer')
def invite_collaborator(request, event_pk):
    event = get_object_or_404(Event, pk=event_pk)
    if not (is_admin(request.user) or event.created_user_id == request.user.id):
        raise PermissionDenied("You can only invite collaborators on events you created.")

    users = User.objects.exclude(pk=request.user.pk).order_by('username')
    if request.method == 'POST':
        to_user_id = request.POST.get('to_user')
        message = request.POST.get('message', '').strip()
        to_user = get_object_or_404(User, pk=to_user_id)
        ConnectionRequest.objects.create(
            from_user=request.user, to_user=to_user, request_type='event_collaboration',
            related_event=event, message=message,
        )
        notify(
            to_user, 'community_request', f'Collaboration request for "{event.name}"',
            f'{request.user.username} invited you to help organize this event.',
            link='/events/community/',
        )
        messages.success(request, f'Invitation sent to {to_user.username}.')
        return redirect('event-detail', pk=event.pk)

    return render(request, 'events/invite_collaborator.html', {'event': event, 'users': users})


@role_required('user')
def request_to_volunteer(request, event_pk):
    event = get_object_or_404(Event, pk=event_pk)
    if request.method == 'POST':
        already = ConnectionRequest.objects.filter(
            from_user=request.user, to_user=event.created_user,
            related_event=event, request_type='volunteer_access', status='pending',
        ).exists()
        if already:
            messages.warning(request, 'You already have a pending volunteer request for this event.')
        else:
            ConnectionRequest.objects.create(
                from_user=request.user, to_user=event.created_user, request_type='volunteer_access',
                related_event=event, message=request.POST.get('message', '').strip(),
            )
            notify(
                event.created_user, 'community_request', f'Volunteer request for "{event.name}"',
                f'{request.user.username} wants to volunteer for this event.',
                link='/events/community/',
            )
            messages.success(request, 'Volunteer request sent.')
    return safe_redirect(request)


class CommunityProfileView(LoginRequiredMixin, DetailView):
    """Minimal read-only 'View Profile' — public account info only."""
    login_url = 'login'
    model = User
    template_name = 'events/community_profile.html'
    context_object_name = 'profile_user'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['role'] = get_role(self.object)
        context['profile'] = getattr(self.object, 'profile', None)
        return context


# ---------------------------------------------------------------------------
# Dashboard widgets — show/hide + up/down reorder, persisted per user.
# ---------------------------------------------------------------------------

from .prefs_meta import ROLE_WIDGETS  # noqa: E402  (kept near point of use)


@login_required(login_url='login')
def toggle_widget(request, key):
    if request.method == 'POST':
        pref, _ = UserPreference.objects.get_or_create(user=request.user)
        hidden = pref.hidden_set()
        if key in hidden:
            hidden.discard(key)
        else:
            hidden.add(key)
        pref.hidden_widgets = ','.join(hidden)
        pref.save()
    return safe_redirect(request, fallback='dashboard')


@login_required(login_url='login')
def reorder_widget(request, key, direction):
    if request.method == 'POST':
        role = get_role(request.user)
        pref, _ = UserPreference.objects.get_or_create(user=request.user)
        order = pref.order_list() or list(ROLE_WIDGETS.get(role, []))
        if key in order:
            idx = order.index(key)
            swap_with = idx - 1 if direction == 'up' else idx + 1
            if 0 <= swap_with < len(order):
                order[idx], order[swap_with] = order[swap_with], order[idx]
                pref.widget_order = ','.join(order)
                pref.save()
    return safe_redirect(request, fallback='dashboard')


# ---------------------------------------------------------------------------
# Admin-only platform pages — replace the old direct redirects to Django
# admin with real in-app pages.
# ---------------------------------------------------------------------------

class AllUsersListView(LoginRequiredMixin, RoleRequiredMixin, ListView):
    login_url = 'login'
    allowed_roles = ['admin']
    model = User
    template_name = 'events/platform_users.html'
    context_object_name = 'accounts'

    def get_queryset(self):
        return User.objects.select_related('profile').order_by('-date_joined')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'All users'
        context['page_desc'] = 'Every account on the platform, across all roles.'
        return context


class AllOrganizersListView(LoginRequiredMixin, RoleRequiredMixin, ListView):
    login_url = 'login'
    allowed_roles = ['admin']
    model = User
    template_name = 'events/platform_users.html'
    context_object_name = 'accounts'

    def get_queryset(self):
        return User.objects.select_related('profile').filter(profile__role='organizer').order_by('-date_joined')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'All organizers'
        context['page_desc'] = 'Accounts with the Organizer role.'
        return context


@role_required('admin')
def platform_settings(request):
    context = {
        'stats': {
            'users': User.objects.count(),
            'organizers': UserProfile.objects.filter(role='organizer').count(),
            'categories': EventCategory.objects.count(),
            'job_categories': JobCategory.objects.count(),
            'events': Event.objects.count(),
        }
    }
    return render(request, 'events/platform_settings.html', context)

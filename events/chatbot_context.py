"""
Role-scoped application data for the Gemini-powered chatbot (Phase 4).

Every number handed to Gemini is computed HERE, straight from the database,
using the same scoping rules as the rest of the app (see events/permissions.py
and finance_views.py/ticket_views.py, which this mirrors). Gemini itself never
touches the database and never receives a query it could run against one —
it only ever sees the plain dict this module returns, so it cannot exceed
this user's role-based permissions no matter how the question is phrased.
"""
from django.contrib.auth.models import User
from django.db.models import Q, Sum
from django.utils import timezone

from .models import Event, EventMember, Ticket, Expense, Sponsorship, EventUserWishList, Notification
from .permissions import get_role


def _event_lifecycle_counts(events_qs, today):
    """Same lifecycle rules as Event.effective_status/lifecycle_label
    (models.py), expressed as queryset filters instead of per-row property
    access so this stays a handful of aggregate queries."""
    base = events_qs.exclude(status__in=['deleted', 'disabled'])
    cancelled = base.filter(status='cancel').count()
    live = base.exclude(status='cancel')
    completed = live.filter(Q(status='completed') | Q(end_date__lt=today)).count()
    upcoming = live.exclude(Q(status='completed') | Q(end_date__lt=today)).filter(start_date__gt=today).count()
    ongoing = live.exclude(Q(status='completed') | Q(end_date__lt=today)).filter(start_date__lte=today, end_date__gte=today).count()
    return {
        'total': events_qs.count(),
        'upcoming': upcoming,
        'ongoing': ongoing,
        'completed': completed,
        'cancelled': cancelled,
        'pending_approval': events_qs.filter(approval_status='pending').count(),
    }


def build_chatbot_context(user):
    """Returns a JSON-serializable dict of everything this user is allowed
    to be told, scoped exactly like the rest of the app:
      - admin: platform-wide
      - organizer: only events they created
      - user: their own registrations/tickets/wishlist
    """
    role = get_role(user)
    today = timezone.now().date()
    ctx = {'role': role}

    if role == 'admin':
        events_qs = Event.objects.all()
        members_qs = EventMember.objects.exclude(attend_status='cancelled')
        tickets_qs = Ticket.objects.all()
        expenses_qs = Expense.objects.all()
        sponsorships_qs = Sponsorship.objects.all()
        ctx['total_registered_users'] = User.objects.count()
    elif role == 'organizer':
        events_qs = Event.objects.filter(created_user=user)
        members_qs = EventMember.objects.filter(event__created_user=user).exclude(attend_status='cancelled')
        tickets_qs = Ticket.objects.filter(event__created_user=user)
        expenses_qs = Expense.objects.filter(event__created_user=user)
        sponsorships_qs = Sponsorship.objects.filter(event__created_user=user)
    else:  # user
        events_qs = Event.objects.filter(approval_status='approved').exclude(status__in=['deleted', 'disabled'])
        members_qs = EventMember.objects.filter(user=user).exclude(attend_status='cancelled')
        tickets_qs = Ticket.objects.filter(user=user)
        expenses_qs = Expense.objects.none()
        sponsorships_qs = Sponsorship.objects.none()

    ctx['events'] = _event_lifecycle_counts(events_qs, today)

    if role in ('admin', 'organizer'):
        ctx['registrations'] = {
            'total': members_qs.count(),
            'approved_attending': members_qs.filter(attend_status__in=['attending', 'completed']).count(),
            'pending_approval': members_qs.filter(attend_status='waiting').count(),
        }
        # "Rejected" registrations aren't a separate DB state in this app —
        # rejecting a registration sets attend_status='cancelled' (see
        # views.reject_registration), same as a user-cancelled one.
        ctx['registrations']['cancelled_or_rejected'] = EventMember.objects.filter(
            event__in=events_qs, attend_status='cancelled'
        ).count()

        checked_in = tickets_qs.filter(checked_in=True).count()
        eligible = tickets_qs.count()  # a Ticket only exists for an approved registration
        ctx['attendance'] = {
            'eligible_registered_participants': eligible,
            'checked_in': checked_in,
            'not_checked_in': tickets_qs.filter(checked_in=False, status='active').count(),
            'attendance_percent': round((checked_in / eligible) * 100, 1) if eligible else 0,
        }

        allocated = events_qs.filter(budget__isnull=False).aggregate(t=Sum('budget__allocated_budget'))['t'] or 0
        approved_expenses = expenses_qs.filter(approval_status='approved').aggregate(t=Sum('amount'))['t'] or 0
        confirmed_sponsorship = sponsorships_qs.filter(status='confirmed').aggregate(t=Sum('amount'))['t'] or 0
        ctx['finance_inr'] = {
            'allocated_budget': float(allocated),
            'approved_expenses': float(approved_expenses),
            'pending_expense_count': expenses_qs.filter(approval_status='pending').count(),
            'confirmed_sponsorship_revenue': float(confirmed_sponsorship),
            'remaining_budget': float(allocated - approved_expenses),
        }
    else:
        ctx['my_registrations'] = {
            'total': members_qs.count(),
            'pending_approval': members_qs.filter(attend_status='waiting').count(),
            'approved_attending': members_qs.filter(attend_status__in=['attending', 'completed']).count(),
        }
        ctx['my_tickets_checked_in'] = tickets_qs.filter(checked_in=True).count()
        ctx['my_wishlist_count'] = EventUserWishList.objects.filter(user=user).count()

    ctx['unread_notifications'] = Notification.objects.filter(user=user, is_read=False).count()
    return ctx

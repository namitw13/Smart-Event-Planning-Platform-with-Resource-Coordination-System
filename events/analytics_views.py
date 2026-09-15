"""
Analytics Dashboard (Phase 4).

Every number here is computed server-side from the actual database via
Django ORM aggregation — nothing is hardcoded/demo data. Scoping mirrors
finance_views.finance_dashboard: Admin sees the whole platform, Organizer
sees only events they created, and User is blocked by @role_required
itself (not just by hiding the nav link), matching the rest of the app's
RBAC (events/permissions.py, events/mixins.py).

Demographics (gender/age) are intentionally NOT included: UserProfile has
no such fields today (see events/models.py), and the phase-4 spec is
explicit that this must not invent database fields or fake data to
populate a demographics section — the template says so plainly instead.

Attendance % follows the spec's own formula:
    checked-in / eligible registered participants x 100
where "eligible registered participants" = participants who hold a Ticket
(a Ticket only ever exists for an approved registration — see
Ticket/EventMember in models.py), matching the definition already used by
events/ticket_views.py's attendance_reports.
"""
from django.db.models import Count, Q, Sum
from django.shortcuts import render
from django.utils import timezone

from .models import Event, EventMember, Ticket, Expense, Sponsorship
from .mixins import role_required
from .permissions import is_admin


def _scope_events(request):
    if is_admin(request.user):
        return Event.objects.all()
    return Event.objects.filter(created_user=request.user)


def _apply_filters(request, events_qs, today):
    event_id = request.GET.get('event')
    status = request.GET.get('status')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')

    if event_id:
        events_qs = events_qs.filter(pk=event_id)
    if status == 'upcoming':
        events_qs = events_qs.exclude(status__in=['cancel', 'deleted', 'disabled']).exclude(
            Q(status='completed') | Q(end_date__lt=today)).filter(start_date__gt=today)
    elif status == 'ongoing':
        events_qs = events_qs.exclude(status__in=['cancel', 'deleted', 'disabled']).exclude(
            Q(status='completed') | Q(end_date__lt=today)).filter(start_date__lte=today, end_date__gte=today)
    elif status == 'completed':
        events_qs = events_qs.exclude(status__in=['cancel', 'deleted', 'disabled']).filter(
            Q(status='completed') | Q(end_date__lt=today))
    elif status == 'cancelled':
        events_qs = events_qs.filter(status='cancel')
    if date_from:
        events_qs = events_qs.filter(start_date__gte=date_from)
    if date_to:
        events_qs = events_qs.filter(start_date__lte=date_to)
    return events_qs


@role_required('admin', 'organizer')
def analytics_dashboard(request):
    today = timezone.now().date()
    base_events = _scope_events(request)
    events_qs = _apply_filters(request, base_events, today)

    live = events_qs.exclude(status__in=['deleted', 'disabled', 'cancel'])
    event_stats = {
        'total': events_qs.count(),
        'upcoming': live.exclude(Q(status='completed') | Q(end_date__lt=today)).filter(start_date__gt=today).count(),
        'ongoing': live.exclude(Q(status='completed') | Q(end_date__lt=today)).filter(start_date__lte=today, end_date__gte=today).count(),
        'completed': live.filter(Q(status='completed') | Q(end_date__lt=today)).count(),
        'cancelled': events_qs.filter(status='cancel').count(),
        'pending_approval': events_qs.filter(approval_status='pending').count(),
    }

    members_qs = EventMember.objects.filter(event__in=events_qs)
    registration_stats = {
        'total': members_qs.count(),
        'approved': members_qs.filter(attend_status__in=['attending', 'completed']).count(),
        'pending': members_qs.filter(attend_status='waiting').count(),
        # Rejecting a registration sets attend_status='cancelled' (see
        # views.reject_registration) — there's no distinct "rejected" DB
        # state to report separately from a user-initiated cancellation.
        'cancelled_or_rejected': members_qs.filter(attend_status='cancelled').count(),
    }

    tickets_qs = Ticket.objects.filter(event__in=events_qs)
    eligible = tickets_qs.count()
    checked_in = tickets_qs.filter(checked_in=True).count()
    attendance_stats = {
        'eligible': eligible,
        'checked_in': checked_in,
        'absent': tickets_qs.filter(checked_in=False, status='active').count(),
        'percent': round((checked_in / eligible) * 100, 1) if eligible else 0,
    }

    # Per-event comparison (top 8 by registrations) for the chart + table.
    event_breakdown = list(
        events_qs.annotate(
            reg_count=Count('eventmember', filter=~Q(eventmember__attend_status='cancelled'), distinct=True),
            checked_in_count=Count('tickets', filter=Q(tickets__checked_in=True), distinct=True),
            ticket_count=Count('tickets', distinct=True),
        ).order_by('-reg_count')[:8]
    )
    for ev in event_breakdown:
        ev.attendance_pct = round((ev.checked_in_count / ev.ticket_count) * 100, 1) if ev.ticket_count else 0

    ranked_by_attendance = sorted(
        [ev for ev in event_breakdown if ev.ticket_count], key=lambda e: e.attendance_pct, reverse=True
    )
    most_registered = event_breakdown[0] if event_breakdown else None
    most_attended = max(event_breakdown, key=lambda e: e.checked_in_count, default=None)
    highest_attendance_pct = ranked_by_attendance[0] if ranked_by_attendance else None
    lowest_attendance_pct = ranked_by_attendance[-1] if ranked_by_attendance else None

    expenses_qs = Expense.objects.filter(event__in=events_qs)
    sponsorships_qs = Sponsorship.objects.filter(event__in=events_qs)
    allocated = events_qs.filter(budget__isnull=False).aggregate(t=Sum('budget__allocated_budget'))['t'] or 0
    approved_expenses = expenses_qs.filter(approval_status='approved').aggregate(t=Sum('amount'))['t'] or 0
    confirmed_sponsorship = sponsorships_qs.filter(status='confirmed').aggregate(t=Sum('amount'))['t'] or 0
    remaining = allocated - approved_expenses
    finance_stats = {
        'allocated_budget': allocated,
        'approved_expenses': approved_expenses,
        'confirmed_sponsorship_revenue': confirmed_sponsorship,
        'remaining_budget': remaining,
        'utilization_percent': round((approved_expenses / allocated) * 100, 1) if allocated else 0,
    }

    context = {
        'is_admin_view': is_admin(request.user),
        'filter_events': base_events.order_by('name'),
        'selected_event': request.GET.get('event', ''),
        'selected_status': request.GET.get('status', ''),
        'date_from': request.GET.get('date_from', ''),
        'date_to': request.GET.get('date_to', ''),
        'event_stats': event_stats,
        'registration_stats': registration_stats,
        'attendance_stats': attendance_stats,
        'finance_stats': finance_stats,
        'event_breakdown': event_breakdown,
        'most_registered': most_registered,
        'most_attended': most_attended,
        'highest_attendance_pct': highest_attendance_pct,
        'lowest_attendance_pct': lowest_attendance_pct,
        'chart_labels': [ev.name for ev in event_breakdown],
        'chart_registrations': [ev.reg_count for ev in event_breakdown],
        'chart_checked_in': [ev.checked_in_count for ev in event_breakdown],
    }
    return render(request, 'events/analytics_dashboard.html', context)

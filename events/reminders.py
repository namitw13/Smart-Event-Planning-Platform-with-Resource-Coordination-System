"""
Phase 2 — Scheduled Event Reminders.

Core logic lives here, independent of *how* it gets triggered, so it can
later be wired into a real scheduler (cron, Celery beat, django-crontab,
etc.) without touching this module — only a new thin trigger needs to call
`run_event_reminders()`. The management command
(events/management/commands/send_event_reminders.py) is exactly that: a
thin CLI wrapper around this function.

Reuses the existing Notification model / notify() helper for the actual
user-visible messages — nothing new is introduced there beyond one extra
notif_type ('event_started'). The only new persistent thing is
EventReminderLog, a small idempotency ledger (not a second notification
system) that makes re-running this any number of times a no-op for
already-sent reminders.

Event only stores DateFields (start_date/end_date), not times, so "24
hours before" is necessarily approximated as "the calendar day before
start_date" — see REMINDER_WINDOW_DAYS below.
"""
from datetime import timedelta

from django.utils import timezone

from .models import Event, EventMember, EventReminderLog
from .notify import notify

REMINDER_WINDOW_DAYS = 1  # "24 hours before" ~= the day before start_date (date-only granularity)


def eligible_members(event):
    """Registered users who should hear about this event at all. Mirrors
    the exclusion rule already used elsewhere (notify_event_members): a
    'cancelled' registration is the only state that opts a user out —
    that covers both a user cancelling their own registration and an
    organizer rejecting it (this model has no separate 'rejected' state;
    rejection is implemented as attend_status='cancelled')."""
    return EventMember.objects.filter(event=event).exclude(attend_status='cancelled').select_related('user')


def _send_once(event, user, reminder_type, notif_type, title, description, link):
    """The EventReminderLog row IS the idempotency check: unique_together
    on (event, user, reminder_type) means a second attempt to log the same
    reminder simply finds the existing row and does nothing. Only on the
    row actually being created do we create the visible Notification."""
    _log, created = EventReminderLog.objects.get_or_create(
        event=event, user=user, reminder_type=reminder_type,
    )
    if created:
        notify(user, notif_type, title, description, link)
    return created


def send_completion_notifications(event):
    """Idempotent — safe to call from both the manual 'mark as completed'
    admin/organizer action (UpdateEventStatusView) and this module's own
    automatic end-of-event detection. Whichever path notices completion
    first "wins"; the other becomes a no-op via the same log table, so an
    attendee is never told an event completed twice."""
    link = f'/events/detail/{event.pk}'
    sent = 0
    for member in eligible_members(event):
        if _send_once(
            event, member.user, 'event_completed', 'event_completed',
            f'"{event.name}" is complete',
            'Thanks for attending \u2014 this event has been marked complete.',
            link,
        ):
            sent += 1
    return sent


def run_event_reminders(reference_time=None):
    """The whole scheduled job in one call.

    `reference_time` is injectable (defaults to timezone.now()) precisely
    so this can be exercised in tests — or by a future scheduler with its
    own clock — for "the day before" / "the day of" / "mid-event" /
    "after the event" without waiting on the real calendar.

    Returns a dict of how many *new* notifications were created per
    reminder type, for logging/testing.
    """
    now = reference_time or timezone.now()
    today = now.date()

    counts = {'reminder_24h': 0, 'starts_today': 0, 'event_started': 0, 'event_completed': 0}

    # Only Approved events are ever reminder-eligible: Draft/Pending/
    # Rejected (approval_status != 'approved') and anything manually
    # cancelled/disabled/deleted (status) are skipped outright, regardless
    # of their dates.
    events = Event.objects.filter(approval_status='approved').exclude(status__in=['cancel', 'deleted', 'disabled'])

    for event in events:
        link = f'/events/detail/{event.pk}'
        is_completed = event.status == 'completed' or event.end_date < today

        if is_completed:
            counts['event_completed'] += send_completion_notifications(event)
            continue

        members = list(eligible_members(event))
        if not members:
            continue

        if event.start_date - today == timedelta(days=REMINDER_WINDOW_DAYS):
            for member in members:
                if _send_once(
                    event, member.user, 'reminder_24h', 'event_reminder',
                    f'"{event.name}" is coming up',
                    f'Reminder: this event starts {event.start_date:%b %d, %Y} \u2014 less than 24 hours away.',
                    link,
                ):
                    counts['reminder_24h'] += 1

        elif event.start_date == today:
            for member in members:
                if _send_once(
                    event, member.user, 'starts_today', 'event_starts_today',
                    f'"{event.name}" is today',
                    'This event is happening today \u2014 we hope to see you there!',
                    link,
                ):
                    counts['starts_today'] += 1

        elif event.start_date < today <= event.end_date:
            # Event has already begun (a multi-day event, past its first
            # day but not yet over) and the day-of "starts today" ping
            # already fired earlier — this is the distinct "now underway"
            # notice for the following day(s).
            for member in members:
                if _send_once(
                    event, member.user, 'event_started', 'event_started',
                    f'"{event.name}" is underway',
                    'This event is currently in progress.',
                    link,
                ):
                    counts['event_started'] += 1

    return counts

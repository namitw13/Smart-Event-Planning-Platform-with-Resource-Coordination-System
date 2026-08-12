from django.core.management.base import BaseCommand
from django.utils import timezone
from django.utils.dateparse import parse_datetime, parse_date

from events.reminders import run_event_reminders


class Command(BaseCommand):
    help = (
        "Scan approved events and create Upcoming Event Reminder / Event "
        "Starts Today / Event Started / Event Completed notifications for "
        "registered users, via the existing Notification system. Safe to "
        "run repeatedly (and repeatedly on a schedule) \u2014 an "
        "EventReminderLog idempotency check guarantees no duplicate "
        "notification is ever created for the same event/user/reminder."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--as-of',
            dest='as_of',
            default=None,
            help=(
                "Optional ISO date or datetime to treat as 'now' (e.g. "
                "2026-08-20 or '2026-08-20 09:00'). Useful for testing "
                "reminders without waiting on the real calendar. Defaults "
                "to the actual current time."
            ),
        )

    def handle(self, *args, **options):
        as_of = options.get('as_of')
        reference_time = None
        if as_of:
            reference_time = parse_datetime(as_of)
            if reference_time is None:
                parsed_date = parse_date(as_of)
                if parsed_date is None:
                    self.stderr.write(self.style.ERROR(f"Couldn't parse --as-of value: {as_of!r}"))
                    return
                reference_time = timezone.make_aware(
                    timezone.datetime.combine(parsed_date, timezone.datetime.min.time())
                )

        counts = run_event_reminders(reference_time=reference_time)
        total = sum(counts.values())

        as_of_label = reference_time.strftime('%Y-%m-%d %H:%M') if reference_time else timezone.now().strftime('%Y-%m-%d %H:%M')
        self.stdout.write(self.style.SUCCESS(f'Reminder sweep complete (as of {as_of_label}):'))
        self.stdout.write(f"  24-hour reminders sent:  {counts['reminder_24h']}")
        self.stdout.write(f"  'Starts today' sent:     {counts['starts_today']}")
        self.stdout.write(f"  'Event started' sent:    {counts['event_started']}")
        self.stdout.write(f"  Completion notices sent: {counts['event_completed']}")
        self.stdout.write(self.style.SUCCESS(f'Total new notifications: {total}'))

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
from django.utils import timezone


def mark_existing_events_approved(apps, schema_editor):
    """Every Event row that already exists at the point this migration
    runs predates the approval workflow — it was already being treated as
    live/visible. Mark all of them 'approved' (reviewed by nobody in
    particular, dated now) so this phase doesn't hide or lock out any
    pre-existing event."""
    Event = apps.get_model('events', 'Event')
    Event.objects.all().update(approval_status='approved', reviewed_date=timezone.now())


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('events', '0006_ticket'),
    ]

    operations = [
        migrations.AddField(
            model_name='event',
            name='approval_status',
            field=models.CharField(
                choices=[('draft', 'Draft'), ('pending', 'Pending Approval'), ('approved', 'Approved'), ('rejected', 'Rejected')],
                default='draft',
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name='event',
            name='reviewed_by',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='reviewed_events', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='event',
            name='reviewed_date',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='event',
            name='rejection_reason',
            field=models.CharField(blank=True, max_length=500),
        ),
        migrations.AlterField(
            model_name='notification',
            name='notif_type',
            field=models.CharField(max_length=30, choices=[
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
                ('community_response', 'Organizer Accepted/Rejected Request'),
                ('community_request', 'New Community Request'),
                ('interest_match', 'New Event Matching Your Interests'),
                ('account_update', 'Account Updated'),
            ]),
        ),
        migrations.RunPython(mark_existing_events_approved, noop_reverse),
    ]

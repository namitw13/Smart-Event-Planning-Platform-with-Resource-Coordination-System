from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('events', '0007_event_approval_workflow'),
    ]

    operations = [
        migrations.CreateModel(
            name='EventReminderLog',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('reminder_type', models.CharField(choices=[
                    ('reminder_24h', '24 Hour Reminder'),
                    ('starts_today', 'Starts Today'),
                    ('event_started', 'Event Started'),
                    ('event_completed', 'Event Completed'),
                ], max_length=20)),
                ('sent_date', models.DateTimeField(auto_now_add=True)),
                ('event', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='reminder_logs', to='events.Event')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='event_reminder_logs', to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.AlterUniqueTogether(
            name='eventreminderlog',
            unique_together={('event', 'user', 'reminder_type')},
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
                ('event_started', 'Event Started'),
                ('community_response', 'Organizer Accepted/Rejected Request'),
                ('community_request', 'New Community Request'),
                ('interest_match', 'New Event Matching Your Interests'),
                ('account_update', 'Account Updated'),
            ]),
        ),
    ]

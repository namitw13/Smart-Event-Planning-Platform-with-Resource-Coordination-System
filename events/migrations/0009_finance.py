from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
from decimal import Decimal


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('events', '0008_event_reminder_log'),
    ]

    operations = [
        migrations.CreateModel(
            name='EventBudget',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('allocated_budget', models.DecimalField(decimal_places=2, default=Decimal('0.00'), max_digits=12)),
                ('notes', models.CharField(blank=True, max_length=500)),
                ('created_date', models.DateTimeField(auto_now_add=True)),
                ('updated_date', models.DateTimeField(auto_now=True)),
                ('created_user', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='budgets_created', to=settings.AUTH_USER_MODEL)),
                ('event', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='budget', to='events.Event')),
                ('updated_user', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='budgets_updated', to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name='Expense',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=200)),
                ('description', models.CharField(blank=True, max_length=1000)),
                ('category', models.CharField(choices=[
                    ('venue', 'Venue'), ('food', 'Food & Catering'), ('equipment', 'Equipment'),
                    ('marketing', 'Marketing'), ('transportation', 'Transportation'), ('staff', 'Staff'),
                    ('decorations', 'Decorations'), ('technology', 'Technology'), ('printing', 'Printing'),
                    ('other', 'Other'),
                ], default='other', max_length=20)),
                ('category_other', models.CharField(blank=True, max_length=100)),
                ('amount', models.DecimalField(decimal_places=2, max_digits=12)),
                ('date', models.DateField()),
                ('payee_name', models.CharField(help_text='Vendor / payee — plain text for now.', max_length=200)),
                ('payment_status', models.CharField(choices=[('pending', 'Pending'), ('paid', 'Paid'), ('cancelled', 'Cancelled')], default='pending', max_length=10)),
                ('approval_status', models.CharField(choices=[('pending', 'Pending Approval'), ('approved', 'Approved'), ('rejected', 'Rejected')], default='pending', max_length=10)),
                ('reviewed_date', models.DateTimeField(blank=True, null=True)),
                ('rejection_reason', models.CharField(blank=True, max_length=500)),
                ('notes', models.CharField(blank=True, max_length=1000)),
                ('created_date', models.DateTimeField(auto_now_add=True)),
                ('updated_date', models.DateTimeField(auto_now=True)),
                ('created_user', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='expenses_created', to=settings.AUTH_USER_MODEL)),
                ('event', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='expenses', to='events.Event')),
                ('reviewed_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='reviewed_expenses', to=settings.AUTH_USER_MODEL)),
                ('updated_user', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='expenses_updated', to=settings.AUTH_USER_MODEL)),
            ],
            options={'ordering': ['-date', '-id']},
        ),
        migrations.CreateModel(
            name='Sponsorship',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('sponsor_name', models.CharField(max_length=200)),
                ('contact_person', models.CharField(blank=True, max_length=150)),
                ('email', models.EmailField(blank=True, max_length=254)),
                ('phone', models.CharField(blank=True, max_length=20)),
                ('amount', models.DecimalField(decimal_places=2, max_digits=12)),
                ('sponsorship_type', models.CharField(blank=True, help_text='e.g. Gold, Silver, Platinum, In-Kind', max_length=100)),
                ('status', models.CharField(choices=[
                    ('prospect', 'Prospect'), ('pending', 'Pending'), ('confirmed', 'Confirmed'),
                    ('rejected', 'Rejected'), ('cancelled', 'Cancelled'),
                ], default='prospect', max_length=10)),
                ('notes', models.CharField(blank=True, max_length=1000)),
                ('created_date', models.DateTimeField(auto_now_add=True)),
                ('updated_date', models.DateTimeField(auto_now=True)),
                ('created_user', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='sponsorships_created', to=settings.AUTH_USER_MODEL)),
                ('event', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='sponsorships', to='events.Event')),
                ('updated_user', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='sponsorships_updated', to=settings.AUTH_USER_MODEL)),
            ],
            options={'ordering': ['-created_date']},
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
                ('expense_submitted', 'Expense Submitted for Approval'),
                ('expense_approved', 'Expense Approved'),
                ('expense_rejected', 'Expense Rejected'),
                ('sponsorship_confirmed', 'Sponsorship Confirmed'),
                ('sponsorship_rejected', 'Sponsorship Rejected'),
                ('community_response', 'Organizer Accepted/Rejected Request'),
                ('community_request', 'New Community Request'),
                ('interest_match', 'New Event Matching Your Interests'),
                ('account_update', 'Account Updated'),
            ]),
        ),
    ]

"""
Every real action that should notify someone goes through these two
helpers, so notification creation isn't scattered/duplicated across views.
"""
from .models import Notification


def notify(user, notif_type, title, description='', link=''):
    if user is None:
        return None
    return Notification.objects.create(
        user=user, notif_type=notif_type, title=title,
        description=description, link=link,
    )


def notify_event_members(event, notif_type, title, description='', link='', exclude_user=None):
    """Fan out a notification to everyone actively registered for `event`."""
    from .models import EventMember
    members = EventMember.objects.filter(event=event).exclude(attend_status='cancelled')
    if exclude_user is not None:
        members = members.exclude(user=exclude_user)
    Notification.objects.bulk_create([
        Notification(user=m.user, notif_type=notif_type, title=title, description=description, link=link)
        for m in members
    ])


def notify_admins(notif_type, title, description='', link='', exclude_user=None):
    """Fan out a notification to every Admin account — used for the
    Organizer -> Admin approval workflow (new submission alerts)."""
    from django.contrib.auth.models import User
    from django.db.models import Q
    admins = User.objects.filter(Q(is_superuser=True) | Q(is_staff=True) | Q(profile__role='admin')).distinct()
    if exclude_user is not None:
        admins = admins.exclude(pk=exclude_user.pk)
    Notification.objects.bulk_create([
        Notification(user=u, notif_type=notif_type, title=title, description=description, link=link)
        for u in admins
    ])


def notify_interested_users(event):
    """Lightweight 'New Event Matching Interests' heuristic: notify users
    who have wishlisted a different event in the same category, since
    there's no explicit interests/preferences field to key off of."""
    from .models import EventUserWishList
    interested_user_ids = (
        EventUserWishList.objects
        .filter(event__category=event.category)
        .exclude(event=event)
        .values_list('user_id', flat=True)
        .distinct()
    )
    Notification.objects.bulk_create([
        Notification(
            user_id=uid, notif_type='interest_match',
            title='New event matching your interests',
            description=f'"{event.name}" was just added to {event.category}.',
            link=f'/events/detail/{event.pk}',
        )
        for uid in interested_user_ids
    ])

"""
Central place for role logic so it's defined once and reused everywhere
(views, mixins, context processor, templates) rather than re-implemented
per file.
"""


def get_role(user):
    """Return 'admin' / 'organizer' / 'user', or None for an anonymous user."""
    if not user or not user.is_authenticated:
        return None
    if user.is_superuser or user.is_staff:
        return 'admin'
    profile = getattr(user, 'profile', None)
    return profile.role if profile else 'user'


def is_admin(user):
    return get_role(user) == 'admin'


def is_organizer(user):
    return get_role(user) == 'organizer'


def is_user(user):
    return get_role(user) == 'user'


def owns_event(user, event):
    """Admins are treated as owning everything; organizers only their own."""
    if is_admin(user):
        return True
    return event.created_user_id == user.id

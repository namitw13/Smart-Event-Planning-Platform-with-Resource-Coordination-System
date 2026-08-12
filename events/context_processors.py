from .permissions import get_role


def role_context(request):
    """Adds `user_role` to every template's context, so sidebar/nav/buttons
    can branch on role without every view passing it manually."""
    return {'user_role': get_role(getattr(request, 'user', None))}


def app_shell_context(request):
    """Everything the shared shell (topbar dropdowns, customization panel,
    theme attributes on <html>) needs on every page, resolved once here
    instead of duplicated per-view."""
    user = getattr(request, 'user', None)
    if not user or not user.is_authenticated:
        return {}

    from .models import Notification, ConnectionRequest, UserPreference
    from .prefs_meta import ROLE_WIDGETS, WIDGET_META, BOOLEAN_PREF_FIELDS
    from .permissions import get_role

    pref, _ = UserPreference.objects.get_or_create(user=user)
    role = get_role(user)

    notif_qs = Notification.objects.filter(user=user)
    recent_notifications = notif_qs[:6]
    unread_notification_count = notif_qs.filter(is_read=False).count()

    pending_requests = ConnectionRequest.objects.filter(to_user=user, status='pending').select_related('from_user', 'related_event')
    recent_requests = pending_requests[:6]
    pending_request_count = pending_requests.count()

    hidden = pref.hidden_set()
    all_widgets = []
    for key in ROLE_WIDGETS.get(role, []):
        title, icon, _template = WIDGET_META.get(key, (key.title(), 'fa-square', None))
        all_widgets.append({'key': key, 'title': title, 'icon': icon, 'visible': key not in hidden})

    pref_flags = {field: getattr(pref, field) for field, _label, _css in BOOLEAN_PREF_FIELDS}

    pending_approval_count = 0
    if role == 'admin':
        from .models import Event
        pending_approval_count = Event.objects.filter(approval_status='pending').count()

    return {
        'recent_notifications': recent_notifications,
        'unread_notification_count': unread_notification_count,
        'recent_community_requests': recent_requests,
        'pending_community_count': pending_request_count,
        'prefs': pref,
        'all_widgets': all_widgets,
        'pref_flags': pref_flags,
        'pref_toggle_fields': BOOLEAN_PREF_FIELDS,
        'pending_approval_count': pending_approval_count,
    }

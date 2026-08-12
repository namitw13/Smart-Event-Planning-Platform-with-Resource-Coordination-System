"""
Single source of truth for:
- which dashboard widgets exist per role, and their display metadata
- which boolean style-toggle fields the customization panel controls

Both events/views.py and event_management/views.py import from here instead
of defining these lists themselves, so the panel, the dashboard, and the
reset-to-defaults action can never drift out of sync with each other.
"""

ROLE_WIDGETS = {
    'admin': ['upcoming_events', 'recent_registrations', 'notifications', 'community', 'calendar', 'quick_actions'],
    'organizer': ['upcoming_events', 'recent_registrations', 'notifications', 'community', 'calendar', 'quick_actions'],
    'user': ['upcoming_events', 'wishlist', 'notifications', 'community', 'calendar', 'quick_actions'],
}

# key -> (title, icon, template path)
WIDGET_META = {
    'upcoming_events': ('Upcoming Events', 'fa-calendar-alt', 'base/widgets/upcoming_events.html'),
    'wishlist': ('Wishlist', 'fa-heart', 'base/widgets/wishlist.html'),
    'notifications': ('Notifications', 'fa-bell', 'base/widgets/notifications.html'),
    'community': ('Community Feed', 'fa-user-friends', 'base/widgets/community.html'),
    'calendar': ('Calendar', 'fa-calendar-day', 'base/widgets/calendar.html'),
    'recent_registrations': ('Recent Registrations', 'fa-user-check', 'base/widgets/recent_registrations.html'),
    'quick_actions': ('Quick Actions', 'fa-bolt', 'base/widgets/quick_actions.html'),
}

# Field name on UserPreference -> (checkbox label, CSS class applied to <html> when True)
BOOLEAN_PREF_FIELDS = [
    ('no_navbar_border', 'No navbar border', 'no-navbar-border'),
    ('body_small_text', 'Body small text', 'body-small-text'),
    ('navbar_small_text', 'Navbar small text', 'navbar-small-text'),
    ('sidebar_small_text', 'Sidebar nav small text', 'sidebar-small-text'),
    ('footer_small_text', 'Footer small text', 'footer-small-text'),
    ('sidebar_flat', 'Sidebar nav flat style', 'sidebar-flat'),
    ('sidebar_legacy', 'Sidebar nav legacy style', 'sidebar-legacy'),
    ('sidebar_compact', 'Sidebar nav compact', 'sidebar-compact'),
    ('sidebar_child_indent', 'Sidebar nav child indent', 'sidebar-child-indent'),
    ('sidebar_hover_expand', 'Expand sidebar on hover when collapsed', 'sidebar-hover-expand'),
    ('brand_small_text', 'Brand small text', 'brand-small-text'),
]

PREF_DEFAULTS = {
    'theme': 'light',
    'accent': 'orange',
    'density': 'comfortable',
    'sidebar_collapsed': False,
    'widget_order': '',
    'hidden_widgets': '',
    **{field: False for field, _, _ in BOOLEAN_PREF_FIELDS},
}


def reset_preference(pref):
    """Reset a UserPreference instance to defaults in-place. Caller saves."""
    for field, value in PREF_DEFAULTS.items():
        setattr(pref, field, value)
    return pref

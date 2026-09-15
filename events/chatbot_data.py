"""
Platform Guide Chatbot — Phase 4.

Deliberately NOT a general-purpose AI chatbot and NOT wired to any
external/paid API: it's a small local keyword-matched FAQ, structured as a
flat list of intents. Each intent lists which role(s) it's relevant to;
role filtering happens here on the backend (chatbot_views.answer()), not
just by hiding suggestions in the UI, so a User can never be handed
Admin/Organizer-only guidance or links even by asking a leading question.

`link` values reference real Django url names (see events/urls.py and
event_management/urls.py) — reverse() is used at request time so a broken
or renamed url immediately surfaces as an error rather than silently
serving a dead link.
"""

ALL_ROLES = ('admin', 'organizer', 'user')

INTENTS = [
    # ---- Orientation --------------------------------------------------
    {
        'id': 'what-is-this',
        'roles': ALL_ROLES,
        'keywords': ['what is this', 'what does this platform do', 'about', 'what is eventory', 'purpose'],
        'question': 'What does this platform do?',
        'answer': (
            "This is an event management platform. Organizers create events, Admins review and approve them, "
            "and Users can browse, register, and get a digital ticket. It also handles wishlists, notifications, "
            "attendance tracking, and — for Admins/Organizers — event finances (budgets, expenses, sponsorships)."
        ),
    },
    {
        'id': 'dashboard-sections',
        'roles': ALL_ROLES,
        'keywords': ['dashboard', 'sections mean', 'sidebar', 'navigate', 'navigation', 'menu'],
        'question': 'What does my dashboard show?',
        'answer': (
            "Your dashboard is a quick snapshot — recent events, counts relevant to your role, and shortcuts. "
            "The sidebar on the left groups everything by area (Events, Finance, Account, etc.) and can be "
            "collapsed with the icon at the top of the sidebar."
        ),
        'link': 'dashboard',
    },
    {
        'id': 'notifications',
        'roles': ALL_ROLES,
        'keywords': ['notification', 'alert', 'bell'],
        'question': 'How do notifications work?',
        'answer': (
            "The bell icon in the top bar shows your recent notifications — registrations, approvals, reminders, "
            "and more. Click it for a preview or open the full list to mark items read or clear them."
        ),
        'link': 'notification-list',
    },
    {
        'id': 'dashboard-customization',
        'roles': ALL_ROLES,
        'keywords': ['customize', 'customization', 'theme', 'accent color', 'dark mode', 'widget', 'reorder'],
        'question': 'How do I customize my dashboard?',
        'answer': (
            "Open the Customize panel (the sliders icon near the top of the sidebar) to change theme, accent "
            "color, density, and which dashboard widgets are visible — you can drag to reorder them, and reset "
            "to defaults any time."
        ),
    },
    {
        'id': 'change-password',
        'roles': ALL_ROLES,
        'keywords': ['password', 'change password', 'reset password', 'forgot password'],
        'question': 'How do I change my password?',
        'answer': (
            "Go to Profile → Change Password. Enter your current password, then your new password twice. "
            "You'll see a confirmation and can log in with the new password right away."
        ),
        'link': 'change-password',
    },
    {
        'id': 'profile-settings',
        'roles': ALL_ROLES,
        'keywords': ['profile', 'account settings', 'my account', 'edit profile'],
        'question': 'Where do I manage my profile?',
        'answer': "Your profile page has your account details and a link to Change Password. Click your name/avatar in the top bar, or use the sidebar's Account section.",
        'link': 'profile',
    },
    {
        'id': 'roles-explainer',
        'roles': ALL_ROLES,
        'keywords': ['role', 'what can i do', 'permission', 'what am i allowed'],
        'question': 'What can my role do?',
        'answer': None,  # filled in dynamically per-role in chatbot_views.py
    },

    # ---- User -----------------------------------------------------------
    {
        'id': 'register-event',
        'roles': ('user',),
        'keywords': ['register for an event', 'register', 'sign up for event', 'join event', 'how to register'],
        'question': 'How do I register for an event?',
        'answer': (
            "Go to Browse Events, open any approved event, and click Register. You'll see it under "
            "My Registrations right away, and it becomes an active registration once accepted."
        ),
        'link': 'browse-events',
    },
    {
        'id': 'my-registrations',
        'roles': ('user',),
        'keywords': ['my registrations', 'registered events', 'check my registration', 'registration status'],
        'question': 'Where do I see my registrations?',
        'answer': "My Registrations lists every event you've registered for, along with its status.",
        'link': 'my-registrations',
    },
    {
        'id': 'wishlist',
        'roles': ('user',),
        'keywords': ['wishlist', 'save event', 'bookmark'],
        'question': 'How do I wishlist an event?',
        'answer': (
            "On any approved, upcoming event, click the wishlist/heart icon. Manage saved events any time under "
            "My Wishlist. (Completed events can't be added, since they've already happened.)"
        ),
        'link': 'my-wishlist',
    },
    {
        'id': 'tickets',
        'roles': ('user',),
        'keywords': ['ticket', 'digital ticket', 'qr code', 'download ticket'],
        'question': 'Where are my tickets?',
        'answer': (
            "My Tickets has a QR-coded digital ticket for every registration that's been accepted — you can "
            "view, download as PDF, or save the QR image directly."
        ),
        'link': 'my-tickets',
    },
    {
        'id': 'qr-attendance-user',
        'roles': ('user',),
        'keywords': ['attendance', 'check in', 'checked in', 'scan'],
        'question': 'How does attendance/check-in work?',
        'answer': "At the event, an Organizer or Admin scans your ticket's QR code (or enters the code manually) to check you in — no action needed from you beyond having your ticket ready.",
    },
    {
        'id': 'event-approval-user',
        'roles': ('user',),
        'keywords': ['event approval', 'why not visible', 'pending event'],
        'question': 'Why don\u2019t I see every event?',
        'answer': "Only events an Admin has approved (and that haven't already finished) show up in Browse Events — that keeps the listings reliable.",
        'link': 'browse-events',
    },

    # ---- Organizer --------------------------------------------------
    {
        'id': 'create-event',
        'roles': ('organizer',),
        'keywords': ['create an event', 'create event', 'new event', 'add event', 'how to create'],
        'question': 'How do I create an event?',
        'answer': (
            "Use New Event in the sidebar. Fill in the details — the date can't be in the past. You can Save as "
            "Draft to keep editing, or Submit for Approval to send it straight to an Admin."
        ),
        'link': 'event-create',
    },
    {
        'id': 'event-pending',
        'roles': ('organizer',),
        'keywords': ['pending approval', 'why is my event pending', 'event not approved', 'approval status'],
        'question': 'Why is my event pending approval?',
        'answer': (
            "Every event you submit needs an Admin's review before it goes live for Users — that's the Planning "
            "→ Approval → Execution → Completion lifecycle. Check My Events for its current status and, if "
            "rejected, the reason given."
        ),
        'link': 'my-events',
    },
    {
        'id': 'manage-participants',
        'roles': ('organizer',),
        'keywords': ['manage participants', 'attendee list', 'registrations for my event', 'approve registration'],
        'question': 'How do I manage my event\u2019s participants?',
        'answer': "Join Event List shows everyone registered for your events, where you can approve or reject individual registrations.",
        'link': 'join-event-list',
    },
    {
        'id': 'attendance-organizer',
        'roles': ('organizer',),
        'keywords': ['check attendance', 'attendance tracking', 'who attended'],
        'question': 'How do I check attendance?',
        'answer': "Use QR Verification during the event to scan/check in attendees. Full attendance analytics are Admin-only, but attendee lists for your own events are always available.",
        'link': 'qr-verification',
    },
    {
        'id': 'finance-organizer',
        'roles': ('organizer',),
        'keywords': ['finance', 'financial', 'budget', 'money'],
        'question': 'How do I manage event finances?',
        'answer': (
            "My Financials shows your events' budgets (set by an Admin), plus your expenses and sponsorships. "
            "Add an expense from an event's Financials page — an Admin approves or rejects it before it counts "
            "as actual spend."
        ),
        'link': 'finance-dashboard',
    },
    {
        'id': 'sponsorship-organizer',
        'roles': ('organizer',),
        'keywords': ['sponsorship', 'sponsor'],
        'question': 'How do I manage sponsorships?',
        'answer': "From an event's Financials page, add a sponsorship record and update its status as it progresses. Only a Confirmed sponsorship counts toward revenue.",
        'link': 'finance-dashboard',
    },
    {
        'id': 'completed-events-organizer',
        'roles': ('organizer',),
        'keywords': ['completed event', 'past event', 'finished event'],
        'question': 'Where do my finished events go?',
        'answer': "Once an event's end date passes, it moves out of My Events into Completed Events — you can still view its details, participants, attendance, and financial records there, just not edit them.",
        'link': 'complete-event',
    },

    # ---- Admin --------------------------------------------------
    {
        'id': 'approve-event-admin',
        'roles': ('admin',),
        'keywords': ['approve an event', 'approve event', 'event approval admin', 'review event'],
        'question': 'How do I approve an event?',
        'answer': "Pending Approvals lists every Organizer-submitted event awaiting review — approve or reject (with a reason) right from there, or from the event's own page.",
        'link': 'pending-approvals',
    },
    {
        'id': 'manage-users',
        'roles': ('admin',),
        'keywords': ['manage users', 'all users', 'organizers list', 'user management'],
        'question': 'How do I manage users?',
        'answer': "All Users and All Organizers, under Users & Organizers in the sidebar, list every account on the platform.",
        'link': 'all-users',
    },
    {
        'id': 'approve-registration-admin',
        'roles': ('admin',),
        'keywords': ['approve registration', 'registration approval'],
        'question': 'How do I approve registrations?',
        'answer': "Join Event List shows every registration across the platform, with Approve/Reject actions.",
        'link': 'join-event-list',
    },
    {
        'id': 'verify-tickets',
        'roles': ('admin',),
        'keywords': ['verify ticket', 'qr verification', 'scan ticket'],
        'question': 'How do I verify tickets?',
        'answer': "QR Verification lets you scan a ticket's QR code or enter its code manually to check an attendee in.",
        'link': 'qr-verification',
    },
    {
        'id': 'finance-admin',
        'roles': ('admin',),
        'keywords': ['finance', 'financial', 'budget', 'expense approval'],
        'question': 'How do I manage event finances?',
        'answer': (
            "The Financial Dashboard gives you platform-wide budget/expense/sponsorship totals. Set or edit an "
            "event's budget from its own Financials page, and review Pending Expenses to approve or reject "
            "Organizer-submitted spend."
        ),
        'link': 'finance-dashboard',
    },
    {
        'id': 'platform-settings',
        'roles': ('admin',),
        'keywords': ['platform settings', 'site settings', 'configuration'],
        'question': 'How do I access platform settings?',
        'answer': "Platform Settings, under Users & Organizers in the sidebar, holds site-wide configuration.",
        'link': 'platform-settings',
    },
    {
        'id': 'completed-events-admin',
        'roles': ('admin',),
        'keywords': ['completed event', 'delete event', 'past event'],
        'question': 'How do I manage completed events?',
        'answer': "Completed Events lists every finished event. You can view its full history there — and it's the only place an event can be permanently deleted, with a confirmation step first.",
        'link': 'complete-event',
    },
]


ROLE_EXPLAINERS = {
    'user': (
        "As a User you can: browse and register for approved events, manage your wishlist, view your digital "
        "tickets and QR codes, and track your registrations. You don't have access to event creation, approvals, "
        "or financial management."
    ),
    'organizer': (
        "As an Organizer you can: create events (which need Admin approval), manage your own events' "
        "participants and attendance, and manage your own events' budgets, expenses, and sponsorships. "
        "You can't approve your own event or your own expenses, and you can't see other Organizers' events or "
        "financial records."
    ),
    'admin': (
        "As an Admin you have full platform access: approve/reject events and expenses, manage users, verify "
        "tickets and attendance, and see every event's financial data. You're the only role that can delete a "
        "completed event."
    ),
}

WELCOME_MESSAGE = (
    "Hi! I'm your Event Platform Guide. I can help you navigate the platform and understand how everything "
    "works. What would you like help with?"
)

FALLBACK_ANSWER = (
    "I don't have a specific answer for that yet, but here's what I can help with \u2014 try one of the "
    "suggestions below, or rephrase your question."
)


def suggested_questions(role, limit=6):
    """A short, role-appropriate starter list for the quick-action chips."""
    items = [i for i in INTENTS if role in i['roles']]
    return items[:limit]


def get_intents_for_role(role):
    return [i for i in INTENTS if role in i['roles']]

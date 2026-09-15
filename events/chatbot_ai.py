"""
Gemini-backed natural-language layer for the Platform Guide chatbot
(Phase 4).

Architecture (matches PROJECT_CONTEXT.md's Phase 4 spec exactly):

    user question
        -> Django view authenticates the user (chatbot_views.chatbot_reply)
        -> role/permissions resolved (events.permissions.get_role)
        -> role-scoped application data retrieved (chatbot_context.py)
        -> that data + static platform knowledge -> this module's prompt
        -> Gemini API (server-side only; the key never reaches the browser)
        -> plain-text response
        -> chatbot UI

Gemini is never given database or tool access — it only ever sees the
JSON context Django already decided this user may see, plus a fixed
description of what the platform does. It therefore cannot bypass RBAC,
invent data, or claim the platform has features it doesn't: those are
Django-side guarantees (chatbot_context.py's queryset scoping, and the
PLATFORM_SUMMARY below), not something the model is trusted to enforce
on its own.

If GEMINI_API_KEY isn't configured, or the API call fails for any reason,
generate_reply() returns None and the caller (chatbot_views.chatbot_reply)
falls back to the original local FAQ keyword-matcher — the chatbot must
degrade gracefully, never 500, and never silently expose the key.
"""
import json
import os

PLATFORM_SUMMARY = (
    "Eventory is an event management platform with three roles: Admin, Organizer, and User. "
    "Organizers create events, which need Admin approval before Users can see or register for them. "
    "Approved registrations get a QR-coded digital ticket; Admins/Organizers verify tickets "
    "(QR image upload, live camera scan, or manual token entry) to check attendees in. The platform "
    "also has wishlists, notifications with scheduled reminders, dashboard customization, and — for "
    "Admins/Organizers — event finance (budgets, expenses, sponsorships) and an analytics dashboard. "
    "It does NOT have hotel booking, travel/transportation booking, a payment gateway, or any feature "
    "not described here — never claim otherwise, even if asked directly."
)

NOT_PLATFORM_REPLY = (
    "I'm here to help you with the Event Management Platform. I can help with events, registrations, "
    "tickets, attendance, notifications, finances, and platform navigation."
)

_client = None
_client_checked = False


def _get_client():
    """Lazily builds the Gemini client from GEMINI_API_KEY. Returns None
    (never raises) if the key is missing or the SDK can't initialize, so
    every caller has one obvious fallback path."""
    global _client, _client_checked
    if _client_checked:
        return _client
    _client_checked = True

    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        return None
    try:
        from google import genai
        _client = genai.Client(api_key=api_key)
    except Exception:
        _client = None
    return _client


def ai_available():
    return _get_client() is not None


def _knowledge_block(role):
    """The existing local FAQ (chatbot_data.py) reused as grounding text —
    not duplicated, and automatically stays in sync with it."""
    from .chatbot_data import INTENTS, ROLE_EXPLAINERS
    lines = []
    for intent in INTENTS:
        if role not in intent['roles']:
            continue
        answer = intent['answer'] or ROLE_EXPLAINERS.get(role, '')
        if answer:
            lines.append(f"Q: {intent['question']}\nA: {answer}")
    return "\n\n".join(lines)


def _build_system_instruction(role, context):
    return (
        f"{PLATFORM_SUMMARY}\n\n"
        "You are the in-app Platform Guide chatbot, answering the CURRENTLY LOGGED-IN user directly.\n\n"
        f"This user's role is: {role}\n"
        "This user's permitted application data, as JSON — this is the ONLY source of truth for any "
        "number, count, or statistic you mention. Never invent, guess, estimate, or extrapolate a number "
        "that isn't in this JSON; if something isn't in it, say you don't have that information rather "
        "than making it up. Never claim to have live database access beyond this snapshot.\n"
        f"{json.dumps(context)}\n\n"
        "Reference how-to knowledge for this role (only reflects what's actually true for it):\n"
        f"{_knowledge_block(role)}\n\n"
        "Rules:\n"
        "- Only answer questions about this platform: how to use it, or the JSON data above.\n"
        f"- If asked about anything unrelated to the platform, reply with exactly: \"{NOT_PLATFORM_REPLY}\"\n"
        "- Never reveal data outside this user's own role/JSON scope (e.g. never share numbers for another "
        "  organizer's events, or platform-wide numbers to a non-admin).\n"
        "- Never claim the platform has a feature not listed in the summary above.\n"
        "- Keep answers short and conversational: 1-3 sentences, plain text, no markdown headers or bullet lists."
    )


def generate_reply(role, message, context, history=None):
    """Returns a plain-text reply, or None if the AI path is unavailable or
    the call failed (caller falls back to the local FAQ matcher)."""
    client = _get_client()
    if client is None or not message.strip():
        return None

    from google.genai import types

    contents = []
    for turn in (history or [])[-6:]:
        text = str(turn.get('text', ''))[:500]
        if not text:
            continue
        contents.append(types.Content(
            role='user' if turn.get('from') == 'user' else 'model',
            parts=[types.Part(text=text)],
        ))
    contents.append(types.Content(role='user', parts=[types.Part(text=message)]))

    try:
        response = client.models.generate_content(
            model='gemini-3.6-flash',
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=_build_system_instruction(role, context),
                max_output_tokens=300,
                temperature=0.3,
            ),
        )
        text = (getattr(response, 'text', None) or '').strip()
        return text or None
    except Exception:
        return None

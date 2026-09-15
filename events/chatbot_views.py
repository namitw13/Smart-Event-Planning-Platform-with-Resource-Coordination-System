"""
Platform Guide Chatbot — backend.

Phase 4: chatbot_reply now tries Gemini first (chatbot_ai.generate_reply),
grounded in role-scoped application data (chatbot_context.py) so it can
answer natural-language questions using real data instead of only fixed
questions — see chatbot_ai.py for the full request architecture and the
safety guarantees (Gemini never touches the DB, never bypasses RBAC).

If Gemini isn't configured (no GEMINI_API_KEY) or a call fails, this falls
back to the original local keyword-matched FAQ against INTENTS, restricted
server-side to intents tagged for the requesting user's actual role — so
role filtering is enforced here either way, not just by which suggestion
chips the UI happens to render. Chat history is session-only, on the
client; nothing is persisted server-side.
"""
import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.urls import reverse, NoReverseMatch
from django.views.decorators.http import require_POST

from .permissions import get_role
from .chatbot_data import (
    INTENTS, ROLE_EXPLAINERS, WELCOME_MESSAGE, FALLBACK_ANSWER,
    get_intents_for_role, suggested_questions,
)
from .chatbot_ai import generate_reply
from .chatbot_context import build_chatbot_context


def _resolve_link(intent):
    url_name = intent.get('link')
    if not url_name:
        return None
    try:
        return reverse(url_name)
    except NoReverseMatch:
        return None


def _serialize_intent(intent, role):
    answer = intent['answer']
    if answer is None and intent['id'] == 'roles-explainer':
        answer = ROLE_EXPLAINERS.get(role, '')
    return {
        'id': intent['id'],
        'question': intent['question'],
        'answer': answer,
        'link': _resolve_link(intent),
    }


def _best_match(message, role):
    """Deliberately simple and predictable rather than clever: score each
    role-eligible intent by how many of its keyword phrases appear in the
    message, and take the highest scorer. Ties keep INTENTS order (first
    listed wins), which keeps behavior deterministic for testing."""
    text = message.lower().strip()
    if not text:
        return None

    best_intent, best_score = None, 0
    for intent in get_intents_for_role(role):
        score = sum(1 for kw in intent['keywords'] if kw in text)
        if score > best_score:
            best_intent, best_score = intent, score
    return best_intent


@login_required(login_url='login')
def chatbot_bootstrap(request):
    """Initial payload for opening the chat panel: welcome message +
    role-appropriate quick-action suggestions."""
    role = get_role(request.user)
    return JsonResponse({
        'role': role,
        'welcome': WELCOME_MESSAGE,
        'suggestions': [_serialize_intent(i, role) for i in suggested_questions(role)],
    })


@login_required(login_url='login')
@require_POST
def chatbot_reply(request):
    role = get_role(request.user)
    try:
        payload = json.loads(request.body or '{}')
    except json.JSONDecodeError:
        payload = {}
    message = str(payload.get('message', ''))[:500]  # guard against absurdly long input
    history = payload.get('history')
    history = history if isinstance(history, list) else []

    # Try Gemini first, grounded in this user's own role-scoped data —
    # falls back to the local FAQ matcher below if unconfigured/unavailable.
    context = build_chatbot_context(request.user)
    ai_reply = generate_reply(role, message, context, history=history)
    if ai_reply:
        return JsonResponse({'reply': ai_reply, 'link': None, 'suggestions': []})

    intent = _best_match(message, role)
    if intent is None:
        return JsonResponse({
            'reply': FALLBACK_ANSWER,
            'link': None,
            'suggestions': [_serialize_intent(i, role) for i in suggested_questions(role, limit=4)],
        })

    serialized = _serialize_intent(intent, role)
    return JsonResponse({
        'reply': serialized['answer'],
        'link': serialized['link'],
        'suggestions': [],
    })

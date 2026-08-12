"""
Enforcement layer for RBAC. These are applied at the view — not just used
to hide buttons in templates — so permissions hold even if someone types a
URL directly or replays a form POST for an object they don't own.
"""
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from .permissions import get_role, owns_event, is_admin


class RoleRequiredMixin:
    """
    Class-based-view mixin: only requests from users whose role is in
    `allowed_roles` may proceed. Must be combined with LoginRequiredMixin
    (listed first in the MRO) so anonymous users hit the login redirect
    before this check ever runs.
    """
    allowed_roles = ()

    def dispatch(self, request, *args, **kwargs):
        if get_role(request.user) not in self.allowed_roles:
            raise PermissionDenied("You don't have permission to access this page.")
        return super().dispatch(request, *args, **kwargs)


class EventOwnerRequiredMixin:
    """
    For views operating on a single Event (pk in the URL): Admins may act
    on any event; Organizers only on events they created. Expects the view
    to be a SingleObjectMixin-based view (UpdateView/DeleteView/...) so
    get_object() is available.
    """

    def dispatch(self, request, *args, **kwargs):
        obj = self.get_object()
        event = obj if obj.__class__.__name__ == 'Event' else getattr(obj, 'event', None)
        if event is not None and not owns_event(request.user, event):
            raise PermissionDenied("You can only manage events you created.")
        return super().dispatch(request, *args, **kwargs)


class EventNotCompletedMixin:
    """
    Blocks edit/delete/manage actions once an event's effective_status is
    'completed' (or cancel/disabled/deleted) — enforced server-side, not
    just by hiding buttons. Admins get a narrow, explicit override for
    actions that opt in via `admin_override = True` on the view (currently
    none do by default; attendance marking handles its own admin
    override separately in ticket_views.py since it isn't Event-object
    based).
    """
    admin_override = False

    def dispatch(self, request, *args, **kwargs):
        obj = self.get_object()
        event = obj if obj.__class__.__name__ == 'Event' else getattr(obj, 'event', None)
        if event is not None and event.registration_locked:
            if not (self.admin_override and is_admin(request.user)):
                raise PermissionDenied(
                    f"This event has {event.effective_status} \u2014 it can no longer be modified."
                )
        return super().dispatch(request, *args, **kwargs)


class EventFinanceAccessMixin:
    """For Create views scoped to an event via <event_pk> in the URL
    (Expense/Sponsorship creation, where there's no existing object yet for
    EventOwnerRequiredMixin's get_object() to check). Admins may act on any
    event; Organizers only on events they created, and only while the
    event isn't locked (completed/cancelled/etc.) \u2014 matching
    EventNotCompletedMixin's admin_override pattern for Update/Delete, so
    an Organizer can't create brand-new financial records against a
    historical event either. Sets self.event for the view to use in
    form_valid/get_context_data."""
    event_url_kwarg = 'event_pk'

    def dispatch(self, request, *args, **kwargs):
        from .models import Event
        from django.shortcuts import get_object_or_404
        self.event = get_object_or_404(Event, pk=kwargs[self.event_url_kwarg])
        if not owns_event(request.user, self.event):
            raise PermissionDenied("You can only manage financial records for events you created.")
        if self.event.registration_locked and not is_admin(request.user):
            raise PermissionDenied(f"This event has {self.event.effective_status} \u2014 new financial records can no longer be added.")
        return super().dispatch(request, *args, **kwargs)


class ExpenseEditableMixin:
    """An Organizer may only edit/delete an Expense while it's still
    Pending or Rejected (see Expense.can_be_edited_by_organizer) — once
    Admin has approved it, further changes would silently bypass the
    review that already happened, so only Admin may touch it after that."""

    def dispatch(self, request, *args, **kwargs):
        obj = self.get_object()
        if not is_admin(request.user) and not obj.can_be_edited_by_organizer:
            raise PermissionDenied("This expense has already been reviewed \u2014 only an Admin can modify it now.")
        return super().dispatch(request, *args, **kwargs)


def role_required(*roles):
    """Function-based-view decorator equivalent of RoleRequiredMixin."""
    def decorator(view_func):
        @wraps(view_func)
        @login_required(login_url='login')
        def _wrapped(request, *args, **kwargs):
            if get_role(request.user) not in roles:
                raise PermissionDenied("You don't have permission to access this page.")
            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator


def safe_redirect(request, fallback='dashboard'):
    """Redirect back to wherever the action was triggered from (a hidden
    `next` field, falling back to HTTP_REFERER), restricted to same-site
    URLs so this can't be abused as an open redirect."""
    try:
        from django.utils.http import url_has_allowed_host_and_scheme as _is_safe_url
    except ImportError:  # Django < 3.0 (this project pins 2.2)
        from django.utils.http import is_safe_url as _is_safe_url

    candidate = request.POST.get('next') or request.META.get('HTTP_REFERER') or ''
    if candidate and _is_safe_url(candidate, allowed_hosts={request.get_host()}):
        return redirect(candidate)
    return redirect(fallback)

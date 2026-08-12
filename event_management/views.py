import json
import calendar as calendar_module
from datetime import date

from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from events.models import EventCategory, Event, EventMember, EventUserWishList, UserProfile, UserPreference
from events.permissions import get_role
from events.notify import notify
from events.prefs_meta import ROLE_WIDGETS, WIDGET_META, BOOLEAN_PREF_FIELDS, reset_preference
from .forms import LoginForm, SignUpForm, ProfileForm


def _visible_widgets(request, role):
    """Resolve this user's widget list: their saved order (if any) minus
    hidden ones, falling back to the role default order."""
    pref, _ = UserPreference.objects.get_or_create(user=request.user)
    base_order = pref.order_list() or list(ROLE_WIDGETS.get(role, []))
    # Any widget that's valid for this role but missing from a saved order
    # (e.g. added after the user last customized) still shows up, appended.
    for key in ROLE_WIDGETS.get(role, []):
        if key not in base_order:
            base_order.append(key)
    hidden = pref.hidden_set()
    visible = [k for k in base_order if k in ROLE_WIDGETS.get(role, []) and k not in hidden]
    widgets = []
    for i, key in enumerate(visible):
        title, icon, template = WIDGET_META.get(key, (key.title(), 'fa-square', None))
        widgets.append({
            'key': key, 'title': title, 'icon': icon, 'template': template,
            'is_first': i == 0, 'is_last': i == len(visible) - 1,
        })
    return widgets, pref


def _widget_context(request, role):
    """Data feeding the individual dashboard widgets. Notifications and
    Community widgets reuse the same context the topbar dropdowns already
    get from the app_shell_context processor — no need to duplicate here."""
    today = date.today()
    ctx = {}

    if role == 'user':
        ctx['upcoming_events'] = (
            Event.objects.filter(eventmember__user=request.user)
            .exclude(eventmember__attend_status='cancelled')
            .filter(start_date__gte=today).order_by('start_date')[:5]
        )
        ctx['wishlist_preview'] = EventUserWishList.objects.filter(user=request.user).select_related('event')[:5]
        cal_events = Event.objects.filter(eventmember__user=request.user).exclude(eventmember__attend_status='cancelled')
    else:
        own_filter = {} if role == 'admin' else {'event__created_user': request.user}
        ctx['upcoming_events'] = Event.objects.filter(
            **({} if role == 'admin' else {'created_user': request.user}),
            start_date__gte=today,
        ).order_by('start_date')[:5]
        ctx['recent_registrations'] = EventMember.objects.filter(**own_filter).select_related('event', 'user').order_by('-id')[:5]
        cal_events = Event.objects.all() if role == 'admin' else Event.objects.filter(created_user=request.user)

    # Mini calendar: current month, days that have an event starting on them
    cal = calendar_module.Calendar(firstweekday=6)  # Sunday-first
    month_days = list(cal.itermonthdates(today.year, today.month))
    event_days = set(cal_events.filter(
        start_date__year=today.year, start_date__month=today.month
    ).values_list('start_date', flat=True))
    ctx['calendar_weeks'] = [month_days[i:i + 7] for i in range(0, len(month_days), 7)]
    ctx['calendar_event_days'] = event_days
    ctx['calendar_today'] = today
    ctx['calendar_month_label'] = today.strftime('%B %Y')

    return ctx


@login_required(login_url='login')
def dashboard(request):
    """Content is scoped per role: Admin sees the whole platform, Organizer
    sees only their own events, User sees their own registrations/wishlist
    plus what's open to browse. Same URL for everyone, per the shared-login
    decision — the *content* is what changes."""
    from django.db.models import Q
    role = get_role(request.user)
    context = {'role': role}
    today = date.today()
    completed_q = Q(status='completed') | Q(end_date__lt=today)

    if role == 'admin':
        context.update(
            user=User.objects.count(),
            event_ctg=EventCategory.objects.count(),
            event=Event.objects.count(),
            complete_event=Event.objects.filter(completed_q).filter(approval_status='approved').exclude(status__in=['cancel', 'deleted', 'disabled']).count(),
            pending_approvals=Event.objects.filter(approval_status='pending').count(),
            events=Event.objects.all().order_by('-id')[:10],
        )
    elif role == 'organizer':
        own_events = Event.objects.filter(created_user=request.user)
        context.update(
            event=own_events.count(),
            complete_event=own_events.filter(completed_q).filter(approval_status='approved').exclude(status__in=['cancel', 'deleted', 'disabled']).count(),
            attendee_count=EventMember.objects.filter(event__created_user=request.user).exclude(attend_status='cancelled').count(),
            pending_approvals=own_events.filter(approval_status='pending').count(),
            events=own_events.order_by('-id')[:10],
        )
    else:  # user
        context.update(
            registration_count=EventMember.objects.filter(user=request.user).exclude(attend_status='cancelled').count(),
            wishlist_count=EventUserWishList.objects.filter(user=request.user).count(),
            events=Event.objects.filter(approval_status='approved').exclude(status__in=['deleted', 'disabled']).order_by('-id')[:6],
        )

    widgets, _pref = _visible_widgets(request, role)
    context['widgets'] = widgets
    context.update(_widget_context(request, role))

    return render(request, 'dashboard.html', context)


def login_page(request):
    forms = LoginForm()
    if request.method == 'POST':
        forms = LoginForm(request.POST)
        if forms.is_valid():
            user = forms.cleaned_data['user']
            login(request, user)
            messages.success(request, f'Welcome back, {user.username}!')
            return redirect('dashboard')
    context = {
        'form': forms
    }
    return render(request, 'login.html', context)


def signup_page(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    form = SignUpForm()
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = User.objects.create_user(
                username=form.cleaned_data['username'],
                email=form.cleaned_data['email'],
                password=form.cleaned_data['password'],
            )
            # The post_save signal on User already created a UserProfile
            # (defaulting to role='user') — update it with what was chosen.
            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.role = form.cleaned_data['role']
            profile.full_name = form.cleaned_data['full_name']
            profile.save()

            messages.success(request, 'Account created — you can log in now.')
            return redirect('login')
    return render(request, 'signup.html', {'form': form})


@login_required(login_url='login')
def profile_page(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = ProfileForm(request.POST, current_user=request.user)
        if form.is_valid():
            profile.full_name = form.cleaned_data['full_name']
            profile.save()
            request.user.email = form.cleaned_data['email']
            request.user.save()
            messages.success(request, 'Profile updated.')
            notify(request.user, 'account_update', 'Your profile was updated')
            return redirect('profile')
    else:
        form = ProfileForm(initial={
            'full_name': profile.full_name,
            'email': request.user.email,
        }, current_user=request.user)

    return render(request, 'profile.html', {'form': form, 'profile': profile})


@login_required(login_url='login')
def change_password_page(request):
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)  # keep the session alive after password change
            messages.success(request, 'Password changed successfully.')
            notify(request.user, 'account_update', 'Your password was changed')
            return redirect('profile')
    else:
        form = PasswordChangeForm(request.user)
    return render(request, 'change_password.html', {'form': form})


@login_required(login_url='login')
@require_POST
def update_preferences(request):
    """Live-customization panel posts here (fetch, not full page load) to
    persist theme/accent/density/sidebar/style-toggle state. Returns JSON
    so the panel can apply changes instantly without a reload."""
    pref, _ = UserPreference.objects.get_or_create(user=request.user)
    try:
        data = json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        data = request.POST

    if 'theme' in data and data['theme'] in dict(UserPreference.THEME_CHOICES):
        pref.theme = data['theme']
    if 'accent' in data and data['accent'] in dict(UserPreference.ACCENT_CHOICES):
        pref.accent = data['accent']
    if 'density' in data and data['density'] in dict(UserPreference.DENSITY_CHOICES):
        pref.density = data['density']

    def _as_bool(value):
        return value if isinstance(value, bool) else str(value).lower() in ('1', 'true', 'yes', 'on')

    if 'sidebar_collapsed' in data:
        pref.sidebar_collapsed = _as_bool(data['sidebar_collapsed'])

    changed_flags = {}
    for field, _label, _css in BOOLEAN_PREF_FIELDS:
        if field in data:
            value = _as_bool(data[field])
            setattr(pref, field, value)
            changed_flags[field] = value

    pref.save()

    return JsonResponse({
        'ok': True,
        'theme': pref.theme, 'accent': pref.accent,
        'density': pref.density, 'sidebar_collapsed': pref.sidebar_collapsed,
        **changed_flags,
    })


@login_required(login_url='login')
@require_POST
def reset_preferences(request):
    """'Reset Dashboard' / 'Restore Default Layout' — restores theme,
    accent, density, sidebar state, style toggles, and widget
    visibility/order all in one action."""
    pref, _ = UserPreference.objects.get_or_create(user=request.user)
    reset_preference(pref)
    pref.save()
    messages.success(request, 'Dashboard restored to default settings.')
    next_url = request.POST.get('next') or 'dashboard'
    return redirect(next_url)


def logut_page(request):
    logout(request)
    messages.success(request, "You've been logged out.")
    return redirect('login')

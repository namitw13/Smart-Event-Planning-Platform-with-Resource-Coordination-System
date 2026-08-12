"""
Phase 3 — Budget / Expense / Sponsorship Management.

Mirrors the conventions already established elsewhere in the app (Event
approval workflow, ticket_views.py as a separate module, the CSV export
pattern in export_attendees_csv) rather than inventing new ones.
"""
import csv

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Sum
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.views.generic import CreateView, UpdateView, DeleteView, ListView

from .models import Event, EventBudget, Expense, Sponsorship
from .finance_forms import EventBudgetForm, ExpenseForm, SponsorshipForm
from .mixins import (
    RoleRequiredMixin, EventOwnerRequiredMixin, EventNotCompletedMixin,
    EventFinanceAccessMixin, ExpenseEditableMixin, role_required, safe_redirect,
)
from .permissions import is_admin, is_organizer, owns_event
from .notify import notify, notify_admins


# ---------------------------------------------------------------------------
# Per-event financial dashboard
# ---------------------------------------------------------------------------

@role_required('admin', 'organizer')
def event_financials(request, event_pk):
    event = get_object_or_404(Event, pk=event_pk)
    if not owns_event(request.user, event):
        raise PermissionDenied("You can only view financial records for events you created.")

    budget = getattr(event, 'budget', None)
    expenses = event.expenses.select_related('created_user', 'reviewed_by').all()
    sponsorships = event.sponsorships.select_related('created_user').all()

    context = {
        'event': event,
        'budget': budget,
        'expenses': expenses,
        'sponsorships': sponsorships,
        'can_manage_budget': is_admin(request.user),
        'can_edit_event_finances': is_admin(request.user) or not event.registration_locked,
    }
    return render(request, 'events/finance/event_financials.html', context)


@role_required('admin')
def manage_event_budget(request, event_pk):
    event = get_object_or_404(Event, pk=event_pk)
    budget = getattr(event, 'budget', None)

    if request.method == 'POST':
        form = EventBudgetForm(request.POST, instance=budget)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.event = event
            obj.updated_user = request.user
            if not obj.pk:
                obj.created_user = request.user
            obj.save()
            messages.success(request, f'Budget saved for "{event.name}".')
            return redirect('event-financials', event_pk=event.pk)
    else:
        form = EventBudgetForm(instance=budget)

    return render(request, 'events/finance/manage_budget.html', {'event': event, 'form': form, 'budget': budget})


# ---------------------------------------------------------------------------
# Expenses
# ---------------------------------------------------------------------------

class ExpenseCreateView(LoginRequiredMixin, RoleRequiredMixin, EventFinanceAccessMixin, CreateView):
    login_url = 'login'
    allowed_roles = ['admin', 'organizer']
    model = Expense
    form_class = ExpenseForm
    template_name = 'events/finance/expense_form.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['event'] = self.event
        context['is_edit'] = False
        return context

    def form_valid(self, form):
        form.instance.event = self.event
        form.instance.created_user = self.request.user
        form.instance.updated_user = self.request.user
        # Same pattern as Event approval: an Admin's own record is
        # self-authoritative and doesn't need review; an Organizer's
        # submission always starts in Pending Approval.
        if is_admin(self.request.user):
            form.instance.approval_status = 'approved'
            form.instance.reviewed_by = self.request.user
            form.instance.reviewed_date = timezone.now()
        else:
            form.instance.approval_status = 'pending'
        response = super().form_valid(form)
        if form.instance.approval_status == 'pending':
            notify_admins(
                'expense_submitted', f'Expense "{form.instance.name}" needs approval',
                f'{self.request.user.username} submitted a \u20b9{form.instance.amount} expense for "{self.event.name}".',
                link=f'/events/{self.event.pk}/financials/',
            )
            messages.success(self.request, f'Expense "{form.instance.name}" was submitted for admin approval.')
        else:
            messages.success(self.request, f'Expense "{form.instance.name}" added.')
        return response

    def get_success_url(self):
        return reverse('event-financials', kwargs={'event_pk': self.event.pk})


class ExpenseUpdateView(LoginRequiredMixin, RoleRequiredMixin, EventOwnerRequiredMixin, EventNotCompletedMixin, ExpenseEditableMixin, UpdateView):
    login_url = 'login'
    allowed_roles = ['admin', 'organizer']
    model = Expense
    form_class = ExpenseForm
    template_name = 'events/finance/expense_form.html'
    admin_override = True  # Admin may still edit financial records after event completion

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['event'] = self.object.event
        context['is_edit'] = True
        return context

    def form_valid(self, form):
        form.instance.updated_user = self.request.user
        messages.success(self.request, f'Expense "{form.instance.name}" updated.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse('event-financials', kwargs={'event_pk': self.object.event.pk})


class ExpenseDeleteView(LoginRequiredMixin, RoleRequiredMixin, EventOwnerRequiredMixin, EventNotCompletedMixin, ExpenseEditableMixin, DeleteView):
    login_url = 'login'
    allowed_roles = ['admin', 'organizer']
    model = Expense
    template_name = 'events/finance/expense_confirm_delete.html'
    admin_override = True

    def get_success_url(self):
        messages.success(self.request, f'Expense "{self.object.name}" deleted.')
        return reverse('event-financials', kwargs={'event_pk': self.object.event.pk})


@role_required('admin')
def approve_expense(request, pk):
    expense = get_object_or_404(Expense, pk=pk)
    if request.method == 'POST':
        if expense.approval_status != 'pending':
            messages.info(request, f'"{expense.name}" isn\u2019t awaiting approval.')
        else:
            expense.approval_status = 'approved'
            expense.reviewed_by = request.user
            expense.reviewed_date = timezone.now()
            expense.rejection_reason = ''
            expense.save()
            messages.success(request, f'Approved expense "{expense.name}".')
            notify(
                expense.created_user, 'expense_approved', f'Expense "{expense.name}" was approved',
                f'\u20b9{expense.amount} for "{expense.event.name}" now counts toward actual expenses.',
                link=f'/events/{expense.event.pk}/financials/',
            )
    return safe_redirect(request, fallback='pending-expenses')


@role_required('admin')
def reject_expense(request, pk):
    expense = get_object_or_404(Expense, pk=pk)
    if request.method == 'POST':
        if expense.approval_status != 'pending':
            messages.info(request, f'"{expense.name}" isn\u2019t awaiting approval.')
        else:
            reason = request.POST.get('reason', '').strip() or 'No reason provided.'
            expense.approval_status = 'rejected'
            expense.reviewed_by = request.user
            expense.reviewed_date = timezone.now()
            expense.rejection_reason = reason
            expense.save()
            messages.success(request, f'Rejected expense "{expense.name}".')
            notify(
                expense.created_user, 'expense_rejected', f'Expense "{expense.name}" was rejected',
                reason, link=f'/events/{expense.event.pk}/financials/',
            )
    return safe_redirect(request, fallback='pending-expenses')


class PendingExpenseListView(LoginRequiredMixin, RoleRequiredMixin, ListView):
    """Admin's queue of Organizer-submitted expenses awaiting a decision."""
    login_url = 'login'
    allowed_roles = ['admin']
    model = Expense
    template_name = 'events/finance/pending_expenses.html'
    context_object_name = 'expenses'

    def get_queryset(self):
        return Expense.objects.filter(approval_status='pending').select_related('event', 'created_user').order_by('created_date')


# ---------------------------------------------------------------------------
# Sponsorships
# ---------------------------------------------------------------------------

class SponsorshipCreateView(LoginRequiredMixin, RoleRequiredMixin, EventFinanceAccessMixin, CreateView):
    login_url = 'login'
    allowed_roles = ['admin', 'organizer']
    model = Sponsorship
    form_class = SponsorshipForm
    template_name = 'events/finance/sponsorship_form.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['event'] = self.event
        context['is_edit'] = False
        return context

    def form_valid(self, form):
        form.instance.event = self.event
        form.instance.created_user = self.request.user
        form.instance.updated_user = self.request.user
        response = super().form_valid(form)
        _notify_sponsorship_status(self.request, form.instance, previous_status=None)
        messages.success(self.request, f'Sponsorship "{form.instance.sponsor_name}" added.')
        return response

    def get_success_url(self):
        return reverse('event-financials', kwargs={'event_pk': self.event.pk})


class SponsorshipUpdateView(LoginRequiredMixin, RoleRequiredMixin, EventOwnerRequiredMixin, EventNotCompletedMixin, UpdateView):
    login_url = 'login'
    allowed_roles = ['admin', 'organizer']
    model = Sponsorship
    form_class = SponsorshipForm
    template_name = 'events/finance/sponsorship_form.html'
    admin_override = True

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['event'] = self.object.event
        context['is_edit'] = True
        return context

    def form_valid(self, form):
        previous_status = Sponsorship.objects.get(pk=self.object.pk).status
        form.instance.updated_user = self.request.user
        response = super().form_valid(form)
        _notify_sponsorship_status(self.request, form.instance, previous_status=previous_status)
        messages.success(self.request, f'Sponsorship "{form.instance.sponsor_name}" updated.')
        return response

    def get_success_url(self):
        return reverse('event-financials', kwargs={'event_pk': self.object.event.pk})


class SponsorshipDeleteView(LoginRequiredMixin, RoleRequiredMixin, EventOwnerRequiredMixin, EventNotCompletedMixin, DeleteView):
    login_url = 'login'
    allowed_roles = ['admin', 'organizer']
    model = Sponsorship
    template_name = 'events/finance/sponsorship_confirm_delete.html'
    admin_override = True

    def get_success_url(self):
        messages.success(self.request, f'Sponsorship "{self.object.sponsor_name}" deleted.')
        return reverse('event-financials', kwargs={'event_pk': self.object.event.pk})


def _notify_sponsorship_status(request, sponsorship, previous_status):
    """Fires only on a genuine transition INTO confirmed/rejected (not on
    every edit, and not on initial creation already in one of those
    states without an actual status change to react to). Mirrors the
    'notify the other side' pattern used across the app: if the Organizer
    made the change, Admin hears about it; if Admin made it on an
    Organizer's event, the Organizer hears about it."""
    if previous_status == sponsorship.status:
        return
    if sponsorship.status not in ('confirmed', 'rejected'):
        return

    notif_type = 'sponsorship_confirmed' if sponsorship.status == 'confirmed' else 'sponsorship_rejected'
    title = f'Sponsorship "{sponsorship.sponsor_name}" {sponsorship.get_status_display().lower()}'
    description = f'\u20b9{sponsorship.amount} for "{sponsorship.event.name}".'
    link = f'/events/{sponsorship.event.pk}/financials/'

    if is_organizer(request.user):
        notify_admins(notif_type, title, description, link=link, exclude_user=request.user)
    elif is_admin(request.user) and sponsorship.event.created_user_id and sponsorship.event.created_user_id != request.user.id:
        notify(sponsorship.event.created_user, notif_type, title, description, link=link)


# ---------------------------------------------------------------------------
# Financial dashboards
# ---------------------------------------------------------------------------

@role_required('admin', 'organizer')
def finance_dashboard(request):
    if is_admin(request.user):
        events_with_budget = Event.objects.filter(budget__isnull=False).select_related('budget')
        expenses_qs = Expense.objects.select_related('event', 'created_user')
        sponsorships_qs = Sponsorship.objects.select_related('event', 'created_user')
        events_scope = Event.objects.all()
    else:
        events_with_budget = Event.objects.filter(created_user=request.user, budget__isnull=False).select_related('budget')
        expenses_qs = Expense.objects.filter(event__created_user=request.user).select_related('event', 'created_user')
        sponsorships_qs = Sponsorship.objects.filter(event__created_user=request.user).select_related('event', 'created_user')
        events_scope = Event.objects.filter(created_user=request.user)

    total_allocated = events_with_budget.aggregate(t=Sum('budget__allocated_budget'))['t'] or 0
    total_approved_expenses = expenses_qs.filter(approval_status='approved').aggregate(t=Sum('amount'))['t'] or 0
    pending_expense_count = expenses_qs.filter(approval_status='pending').count()
    confirmed_sponsorship_revenue = sponsorships_qs.filter(status='confirmed').aggregate(t=Sum('amount'))['t'] or 0
    remaining_budget = total_allocated - total_approved_expenses

    context = {
        'total_allocated': total_allocated,
        'total_approved_expenses': total_approved_expenses,
        'pending_expense_count': pending_expense_count,
        'confirmed_sponsorship_revenue': confirmed_sponsorship_revenue,
        'remaining_budget': remaining_budget,
        'events_with_budget': events_with_budget.order_by('-id')[:10],
        'recent_expenses': expenses_qs.order_by('-created_date')[:8],
        'recent_sponsorships': sponsorships_qs.order_by('-created_date')[:8],
        'events_scope_count': events_scope.count(),
    }
    if is_admin(request.user):
        context['pending_expenses'] = expenses_qs.filter(approval_status='pending').order_by('created_date')[:8]
    return render(request, 'events/finance/finance_dashboard.html', context)


# ---------------------------------------------------------------------------
# CSV exports — same pattern as export_attendees_csv in views.py
# ---------------------------------------------------------------------------

@role_required('admin', 'organizer')
def export_expenses_csv(request, event_pk):
    event = get_object_or_404(Event, pk=event_pk)
    if not owns_event(request.user, event):
        raise PermissionDenied("You can only export financial records for events you created.")

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{event.name}-expenses.csv"'
    writer = csv.writer(response)
    writer.writerow(['Expense', 'Category', 'Amount (INR)', 'Date', 'Payee/Vendor', 'Payment Status', 'Approval Status', 'Created By', 'Created Date'])
    for expense in event.expenses.select_related('created_user').order_by('-date'):
        writer.writerow([
            expense.name, expense.category_label, expense.amount, expense.date,
            expense.payee_name, expense.get_payment_status_display(), expense.get_approval_status_display(),
            expense.created_user.username if expense.created_user else '',
            expense.created_date.strftime('%Y-%m-%d %H:%M'),
        ])
    return response


@role_required('admin', 'organizer')
def export_sponsorships_csv(request, event_pk):
    event = get_object_or_404(Event, pk=event_pk)
    if not owns_event(request.user, event):
        raise PermissionDenied("You can only export financial records for events you created.")

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{event.name}-sponsorships.csv"'
    writer = csv.writer(response)
    writer.writerow(['Sponsor', 'Contact Person', 'Email', 'Phone', 'Amount (INR)', 'Sponsorship Type', 'Status', 'Created By', 'Created Date'])
    for sponsorship in event.sponsorships.select_related('created_user').order_by('-created_date'):
        writer.writerow([
            sponsorship.sponsor_name, sponsorship.contact_person, sponsorship.email, sponsorship.phone,
            sponsorship.amount, sponsorship.sponsorship_type, sponsorship.get_status_display(),
            sponsorship.created_user.username if sponsorship.created_user else '',
            sponsorship.created_date.strftime('%Y-%m-%d %H:%M'),
        ])
    return response


@role_required('admin', 'organizer')
def export_financial_summary_csv(request, event_pk):
    event = get_object_or_404(Event, pk=event_pk)
    if not owns_event(request.user, event):
        raise PermissionDenied("You can only export financial records for events you created.")

    budget = getattr(event, 'budget', None)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{event.name}-financial-summary.csv"'
    writer = csv.writer(response)
    writer.writerow(['Metric', 'Amount (INR)'])
    if budget:
        writer.writerow(['Allocated Budget', budget.allocated_budget])
        writer.writerow(['Planned Expenses', budget.planned_expenses])
        writer.writerow(['Approved (Actual) Expenses', budget.actual_expenses])
        writer.writerow(['Confirmed Sponsorship Revenue', budget.confirmed_sponsorship_revenue])
        writer.writerow(['Remaining Budget', budget.remaining_budget])
        writer.writerow(['Net Balance', budget.net_balance])
        writer.writerow(['Budget Utilization %', f'{budget.utilization_percent:.2f}'])
    else:
        writer.writerow(['No budget has been allocated for this event yet.', ''])
    return response

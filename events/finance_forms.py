from django import forms

from .models import EventBudget, Expense, Sponsorship


class EventBudgetForm(forms.ModelForm):
    class Meta:
        model = EventBudget
        fields = ['allocated_budget', 'notes']
        widgets = {
            'allocated_budget': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class ExpenseForm(forms.ModelForm):
    # approval_status / reviewed_by / reviewed_date / rejection_reason are
    # deliberately NOT in this form — only the dedicated approve/reject
    # views (admin-gated) may set them, exactly like EventForm keeps
    # approval_status out of reach of the Organizer.
    class Meta:
        model = Expense
        fields = [
            'name', 'description', 'category', 'category_other', 'amount',
            'date', 'payee_name', 'payment_status', 'notes',
        ]
        widgets = {
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('category') == 'other' and not cleaned.get('category_other'):
            self.add_error('category_other', 'Please name the category since you selected "Other".')
        return cleaned


class SponsorshipForm(forms.ModelForm):
    class Meta:
        model = Sponsorship
        fields = [
            'sponsor_name', 'contact_person', 'email', 'phone', 'amount',
            'sponsorship_type', 'status', 'notes',
        ]
        widgets = {
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

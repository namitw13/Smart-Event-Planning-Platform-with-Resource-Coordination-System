from django import forms
from betterforms.multiform import MultiModelForm
from django.utils import timezone

from .models import Event, EventImage


class EventForm(forms.ModelForm):

    class Meta:
        model = Event
        fields = ['category', 'name', 'uid', 'description', 'job_category', 'scheduled_status', 'venue', 'start_date', 'end_date', 'points', 'maximum_attende', 'status']
        widgets = {
            'start_date': forms.TextInput(attrs={'class': 'form-control', 'type': 'date'}),
            'end_date': forms.TextInput(attrs={'class': 'form-control', 'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Frontend hint only — the real enforcement is in clean() below,
        # since a browser's date-input min= can always be bypassed.
        today_iso = timezone.now().date().isoformat()
        self.fields['start_date'].widget.attrs['min'] = today_iso
        self.fields['end_date'].widget.attrs['min'] = today_iso

    def clean_uid(self):
        uid = self.cleaned_data['uid']
        qs = Event.objects.filter(uid=uid)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("An event with this UID already exists.")
        return uid

    def clean(self):
        cleaned = super().clean()
        start_date = cleaned.get('start_date')
        end_date = cleaned.get('end_date')
        today = timezone.now().date()

        # Only reject a past start_date when it's NEW or being CHANGED —
        # editing other fields of an event whose (unchanged) start_date
        # has already passed must keep working.
        is_new = self.instance.pk is None
        start_changed = is_new or (self.instance.start_date != start_date)

        if start_date and start_changed and start_date < today:
            self.add_error('start_date', 'Event date and time cannot be in the past.')

        if start_date and end_date and end_date < start_date:
            self.add_error('end_date', 'End date and time must be after the start date and time.')

        return cleaned


class EventImageForm(forms.ModelForm):

    class Meta:
        model = EventImage
        fields = ['image']


class EventCreateMultiForm(MultiModelForm):
    form_classes = {
        'event': EventForm,
        'event_image': EventImageForm,
    }

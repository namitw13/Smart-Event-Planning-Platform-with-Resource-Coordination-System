from django import forms
from betterforms.multiform import MultiModelForm

from .models import Event, EventImage


class EventForm(forms.ModelForm):

    class Meta:
        model = Event
        fields = ['category', 'name', 'uid', 'description', 'job_category', 'scheduled_status', 'venue', 'start_date', 'end_date', 'points', 'maximum_attende', 'status']
        widgets = {
            'start_date': forms.TextInput(attrs={'class': 'form-control', 'type': 'date'}),
            'end_date': forms.TextInput(attrs={'class': 'form-control', 'type': 'date'}),
        }

    def clean_uid(self):
        uid = self.cleaned_data['uid']
        qs = Event.objects.filter(uid=uid)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("An event with this UID already exists.")
        return uid


class EventImageForm(forms.ModelForm):

    class Meta:
        model = EventImage
        fields = ['image']


class EventCreateMultiForm(MultiModelForm):
    form_classes = {
        'event': EventForm,
        'event_image': EventImageForm,
    }

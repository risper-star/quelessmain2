from django import forms
from django.utils import timezone
from .models import Ticket


class TicketForm(forms.ModelForm):
    class Meta:
        model = Ticket
        fields = [
            'customer_name',
            'customer_phone',
            'priority',
            'status',
            'booking_type',
            'scheduled_datetime',
            'notes',
        ]
        widgets = {
            'customer_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Customer name'}),
            'customer_phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Customer phone'}),
            'priority': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'booking_type': forms.Select(attrs={'class': 'form-select'}),
            'scheduled_datetime': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local',
            }),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Notes'}),
        }

    def clean_scheduled_datetime(self):
        value = self.cleaned_data.get('scheduled_datetime')
        if value and value < timezone.now():
            raise forms.ValidationError('Scheduled date and time must be in the future.')
        return value

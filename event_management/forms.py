from django import forms
from django.contrib.auth.models import User


from django.contrib.auth.forms import PasswordChangeForm


class ChangePasswordForm(PasswordChangeForm):
    """Same Django auth/hashing machinery as PasswordChangeForm — only the
    labels and error text are customized to the exact wording requested,
    since Django's stock messages ("Your old password was entered
    incorrectly...", "The two password fields didn't match.") don't match."""
    error_messages = {
        **PasswordChangeForm.error_messages,
        'password_incorrect': 'Current password is incorrect.',
        'password_mismatch': 'New passwords do not match.',
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['old_password'].label = 'Current password'
        self.fields['new_password1'].label = 'New password'
        self.fields['new_password2'].label = 'Confirm new password'
        for field in self.fields.values():
            field.widget.attrs.setdefault('autocomplete', 'off')


class LoginForm(forms.Form):
    username = forms.CharField(widget=forms.TextInput(attrs={
        'class': 'form-control',
        'type': 'text',
        'placeholder': 'Username',
        'autofocus': True,
    }))
    password = forms.CharField(widget=forms.PasswordInput(attrs={
        'class': 'form-control',
        'placeholder': 'Password',
    }))

    def clean(self):
        cleaned_data = super().clean()
        username = cleaned_data.get('username')
        password = cleaned_data.get('password')

        # Both fields missing/blank is already reported per-field by Django
        # (CharField required=True) — this only runs once we actually have
        # both to check, producing the specific, meaningful message the
        # generic "invalid credentials" catch-all was hiding before.
        if username and password:
            user = User.objects.filter(username__iexact=username).first()
            if user is None:
                user = User.objects.filter(email__iexact=username).first()
            if user is None:
                raise forms.ValidationError("We couldn't find an account with that username or email.")
            if not user.is_active:
                raise forms.ValidationError("This account has been deactivated. Contact an admin.")
            if not user.check_password(password):
                raise forms.ValidationError("Incorrect password. Please try again.")
            cleaned_data['user'] = user
        return cleaned_data


class SignUpForm(forms.Form):
    ROLE_CHOICES = (
        ('user', 'User — browse events, register, wishlist'),
        ('organizer', 'Organizer — create and manage events'),
    )

    full_name = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Full name'}),
    )
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Username'}),
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Email address'}),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Password'}),
        min_length=8,
        help_text='At least 8 characters.',
    )
    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Confirm password'}),
    )
    role = forms.ChoiceField(
        choices=ROLE_CHOICES,
        widget=forms.RadioSelect,
        initial='user',
    )

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("That username is already taken.")
        return username

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with that email already exists.")
        return email

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')
        if password and confirm_password and password != confirm_password:
            raise forms.ValidationError("Passwords do not match.")
        return cleaned_data


class ProfileForm(forms.Form):
    full_name = forms.CharField(
        max_length=150, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'class': 'form-control'}),
    )

    def __init__(self, *args, current_user=None, **kwargs):
        self._current_user = current_user
        super().__init__(*args, **kwargs)

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        qs = User.objects.filter(email__iexact=email)
        if self._current_user:
            qs = qs.exclude(pk=self._current_user.pk)
        if qs.exists():
            raise forms.ValidationError("Another account is already using that email.")
        return email

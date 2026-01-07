from django import forms
from accounts.models import User
from .models import ShoutOut

class ShoutOutForm(forms.ModelForm):
    recipients = forms.ModelMultipleChoiceField(
        queryset=User.objects.filter(role="employee"),
        widget=forms.SelectMultiple(attrs={"class": "multi-select"}),
        required=True
    )

    class Meta:
        model = ShoutOut
        fields = ["message", "recipients","image"]
        widgets = {
            "message": forms.Textarea(attrs={"rows": 4, "placeholder": "Write a message..."}),
        }

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("message"):
            raise forms.ValidationError("Message cannot be empty.")
        if not cleaned.get("recipients"):
            raise forms.ValidationError("Select at least one recipient.")
        return cleaned


# forms.py
# forms.py (add to your existing forms)
from django import forms
from django.contrib.auth.forms import PasswordChangeForm
from .models import User

class UserProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = [
            'first_name', 'last_name', 'email', 'username',
            'profile_image', 'phone', 'bio', 'job_title',
            'department', 'location', 'skills'
        ]
        widgets = {
            'bio': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Tell us about yourself...'}),
            'skills': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Python, Django, JavaScript, React...'}),
            'phone': forms.TextInput(attrs={'placeholder': '+1 234 567 8900'}),
            'location': forms.TextInput(attrs={'placeholder': 'New York, USA'}),
            'job_title': forms.TextInput(attrs={'placeholder': 'Software Developer'}),
        }

class ThemeForm(forms.Form):
    THEME_CHOICES = [
        ('light', '🌞 Light Mode'),
        ('dark', '🌙 Dark Mode'),
        ('auto', '⚙️ Auto (System)'),
    ]
    
    COLOR_SCHEME_CHOICES = [
        ('default', '🔵 Blue (Default)'),
        ('green', '🟢 Green'),
        ('purple', '🟣 Purple'),
        ('orange', '🟠 Orange'),
        ('red', '🔴 Red'),
    ]
    
    theme = forms.ChoiceField(
        choices=THEME_CHOICES,
        widget=forms.RadioSelect,
        initial='light'
    )
    
    color_scheme = forms.ChoiceField(
        choices=COLOR_SCHEME_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'}),
        initial='default'
    )
    
    compact_mode = forms.BooleanField(
        required=False,
        label='Use compact mode (denser layout)',
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )

class NotificationSettingsForm(forms.Form):
    email_notifications = forms.BooleanField(
        required=False,
        label='Email notifications',
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    push_notifications = forms.BooleanField(
        required=False,
        label='Push notifications',
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    mention_notifications = forms.BooleanField(
        required=False,
        label='Get notified when mentioned',
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    reaction_notifications = forms.BooleanField(
        required=False,
        label='Get notified on reactions',
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    comment_notifications = forms.BooleanField(
        required=False,
        label='Get notified on comments',
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    digest_email = forms.ChoiceField(
        choices=[
            ('daily', 'Daily Digest'),
            ('weekly', 'Weekly Digest'),
            ('none', 'No Digest'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        initial='daily'
    )

class LanguageForm(forms.Form):
    LANGUAGE_CHOICES = [
        ('en', '🇺🇸 English'),
        ('es', '🇪🇸 Spanish'),
        ('fr', '🇫🇷 French'),
        ('de', '🇩🇪 German'),
        ('hi', '🇮🇳 Hindi'),
        ('zh', '🇨🇳 Chinese'),
        ('ja', '🇯🇵 Japanese'),
        ('ar', '🇸🇦 Arabic'),
        ('ru', '🇷🇺 Russian'),
    ]
    
    language = forms.ChoiceField(
        choices=LANGUAGE_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'}),
        initial='en'
    )
    
    timezone = forms.ChoiceField(
        choices=[
            ('UTC', 'UTC'),
            ('America/New_York', 'Eastern Time (ET)'),
            ('America/Chicago', 'Central Time (CT)'),
            ('America/Denver', 'Mountain Time (MT)'),
            ('America/Los_Angeles', 'Pacific Time (PT)'),
            ('Europe/London', 'London (GMT)'),
            ('Europe/Paris', 'Paris (CET)'),
            ('Asia/Kolkata', 'India (IST)'),
            ('Asia/Tokyo', 'Tokyo (JST)'),
            ('Australia/Sydney', 'Sydney (AEST)'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        initial='UTC'
    )
    
    date_format = forms.ChoiceField(
        choices=[
            ('Y-m-d', 'YYYY-MM-DD (2024-01-15)'),
            ('d/m/Y', 'DD/MM/YYYY (15/01/2024)'),
            ('m/d/Y', 'MM/DD/YYYY (01/15/2024)'),
            ('d M, Y', 'DD MMM, YYYY (15 Jan, 2024)'),
            ('M d, Y', 'MMM DD, YYYY (Jan 15, 2024)'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        initial='M d, Y'
    )
    
    time_format = forms.ChoiceField(
        choices=[
            ('12', '12-hour (2:30 PM)'),
            ('24', '24-hour (14:30)'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        initial='12'
    )

class PrivacySettingsForm(forms.Form):
    profile_visibility = forms.ChoiceField(
        choices=[
            ('public', 'Public (Everyone can see your profile)'),
            ('team', 'Team (Only team members can see)'),
            ('private', 'Private (Only you can see)'),
        ],
        widget=forms.RadioSelect,
        initial='team'
    )
    
    show_email = forms.BooleanField(
        required=False,
        label='Show email address on profile',
        initial=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    show_activity = forms.BooleanField(
        required=False,
        label='Show my activity status',
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    allow_tagging = forms.BooleanField(
        required=False,
        label='Allow others to tag me in posts',
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    data_sharing = forms.ChoiceField(
        choices=[
            ('none', 'Do not share any data'),
            ('anonymous', 'Share anonymous usage data'),
            ('improvement', 'Share data to improve product'),
        ],
        widget=forms.RadioSelect,
        initial='anonymous'
    )

class SecurityForm(forms.Form):
    two_factor_auth = forms.BooleanField(
        required=False,
        label='Enable Two-Factor Authentication (2FA)',
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    login_notifications = forms.BooleanField(
        required=False,
        label='Send email notification for new logins',
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    session_timeout = forms.ChoiceField(
        choices=[
            ('15', '15 minutes'),
            ('30', '30 minutes'),
            ('60', '1 hour'),
            ('240', '4 hours'),
            ('1440', '24 hours'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        initial='60'
    )
# shoutouts/forms.py
from django import forms
from .models import Report, User
from django.core.exceptions import ValidationError

class AdminReportForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = ['status', 'resolution_notes']
        widgets = {
            'resolution_notes': forms.Textarea(attrs={'rows': 4, 'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }

class UserEditForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['email', 'username', 'first_name', 'last_name', 'department', 'role', 'is_active']
        widgets = {
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'department': forms.TextInput(attrs={'class': 'form-control'}),
            'role': forms.Select(attrs={'class': 'form-control'}),
        }    
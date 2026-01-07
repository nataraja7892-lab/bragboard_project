from django import forms
from .models import User
from django.contrib.auth.hashers import make_password

class RegisterForm(forms.ModelForm):
    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={"placeholder": "Password"})
    )
    password2 = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput(attrs={"placeholder": "Confirm Password"})
    )
    first_name = forms.CharField(max_length=30, required=True)
    last_name = forms.CharField(max_length=30, required=True)
    phone = forms.CharField(max_length=20, required=False)
    bio = forms.CharField(widget=forms.Textarea, required=False)
    job_title = forms.CharField(max_length=100, required=False)
    location = forms.CharField(max_length=100, required=False)
    skills = forms.CharField(max_length=500, required=False)

    class Meta:
        model = User
        fields = [
            'email', 'username', 'first_name', 'last_name', 
            'department', 'role', 'profile_image', 'phone',
            'bio', 'job_title', 'location', 'skills'
        ]
        widgets = {
            'profile_image': forms.FileInput(),
            'bio': forms.Textarea(attrs={'rows': 3}),
        }

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get('password1')
        p2 = cleaned.get('password2')

        if p1 != p2:
            raise forms.ValidationError("Passwords do not match")

        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)

        # Set hashed password
        user.password = make_password(self.cleaned_data['password1'])

        # User cannot log in until OTP verification
        user.is_active = False

        # CORRECT ROLE LOGIC
        if self.cleaned_data['role'] == "admin":
            user.is_staff = True
            user.is_superuser = True
        else:
            user.is_staff = False
            user.is_superuser = False

        if commit:
            user.save()

        return user
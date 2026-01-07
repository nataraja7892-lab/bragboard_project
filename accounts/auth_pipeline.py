# accounts/auth_pipeline.py
import random
import string
from django.core.mail import send_mail
from social_core.pipeline.user import get_username as social_get_username
from .models import User, EmailOTP

def create_user(strategy, details, backend, user=None, *args, **kwargs):
    if user:
        return {'is_new': False}
    
    # Generate a unique username
    email = details.get('email')
    if not email:
        return None
    
    # Check if user already exists
    try:
        user = User.objects.get(email=email)
        return {
            'is_new': False,
            'user': user
        }
    except User.DoesNotExist:
        pass
    
    # Create username from email
    username = email.split('@')[0]
    base_username = username
    
    # Ensure username is unique
    counter = 1
    while User.objects.filter(username=username).exists():
        username = f"{base_username}_{counter}"
        counter += 1
    
    # Create new user
    user = User.objects.create(
        email=email,
        username=username,
        first_name=details.get('first_name', ''),
        last_name=details.get('last_name', ''),
        is_active=True,  # Social auth users are auto-activated
    )
    
    # Set random password for social auth users
    random_password = ''.join(random.choices(string.ascii_letters + string.digits, k=16))
    user.set_password(random_password)
    
    # Handle profile image from social auth
    if backend.name == 'google-oauth2':
        picture = kwargs.get('response', {}).get('picture')
        if picture:
            # You might want to download and save the image
            user.profile_image_url = picture
    
    elif backend.name == 'github':
        avatar_url = kwargs.get('response', {}).get('avatar_url')
        if avatar_url:
            user.profile_image_url = avatar_url
    
    # Set default role
    user.role = 'employee'
    
    # Set department from job title if available
    if details.get('job_title'):
        user.job_title = details.get('job_title')
        # You can map job_title to department here
    
    user.save()
    
    # Send welcome email
    send_welcome_email(user)
    
    return {
        'is_new': True,
        'user': user
    }

def send_welcome_email(user):
    """Send welcome email to new social auth users"""
    subject = "Welcome to BragBoard - Account Created"
    message = f"""
    Hello {user.first_name or user.email.split('@')[0]},

    Your account has been successfully created via social login.

    You can now log in to BragBoard using your social account.

    If you want to set a password for direct login, use the "Forgot Password" feature.

    Best regards,
    BragBoard Team
    """
    
    send_mail(
        subject,
        message,
        "noreply@bragboard.com",
        [user.email],
        fail_silently=True,
    )

def associate_by_email(strategy, backend, details, user=None, *args, **kwargs):
    """Associate social account with existing user by email"""
    if user:
        return None
    
    email = details.get('email')
    if email:
        try:
            user = User.objects.get(email=email)
            return {'user': user, 'is_new': False}
        except User.DoesNotExist:
            pass
    return None
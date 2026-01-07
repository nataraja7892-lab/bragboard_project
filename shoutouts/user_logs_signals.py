# shoutouts/user_logs_signals.py
from django.db.models.signals import post_save, pre_save, post_delete
from django.dispatch import receiver
from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.utils import timezone
from .models import UserLog, ShoutOut, Comment, Reaction, PrivateMessage, Report
import json

@receiver(user_logged_in)
def log_user_login(sender, request, user, **kwargs):
    """Log user login"""
    UserLog.objects.create(
        user=user,
        action='login',
        details=f"Logged in from {request.META.get('REMOTE_ADDR', 'Unknown IP')}",
        ip_address=request.META.get('REMOTE_ADDR'),
        user_agent=request.META.get('HTTP_USER_AGENT', ''),
        session_key=request.session.session_key
    )

@receiver(user_logged_out)
def log_user_logout(sender, request, user, **kwargs):
    """Log user logout"""
    if user and user.is_authenticated:
        UserLog.objects.create(
            user=user,
            action='logout',
            details=f"Logged out",
            ip_address=request.META.get('REMOTE_ADDR'),
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
            session_key=request.session.session_key if request.session else None
        )

@receiver(post_save, sender=ShoutOut)
def log_shoutout_create(sender, instance, created, **kwargs):
    """Log shoutout creation"""
    if created:
        UserLog.objects.create(
            user=instance.sender,
            action='shoutout_create',
            details=f"Created shoutout #{instance.id} with {instance.recipients.count()} recipients",
            ip_address=None  # Can be added if request is available
        )

@receiver(post_delete, sender=ShoutOut)
def log_shoutout_delete(sender, instance, **kwargs):
    """Log shoutout deletion"""
    UserLog.objects.create(
        user=instance.sender,
        action='shoutout_delete',
        details=f"Deleted shoutout #{instance.id}",
        ip_address=None
    )

@receiver(post_save, sender=Comment)
def log_comment_create(sender, instance, created, **kwargs):
    """Log comment creation"""
    if created:
        UserLog.objects.create(
            user=instance.user,
            action='comment_create',
            details=f"Commented on shoutout #{instance.shoutout.id}",
            ip_address=None
        )

@receiver(post_delete, sender=Comment)
def log_comment_delete(sender, instance, **kwargs):
    """Log comment deletion"""
    UserLog.objects.create(
        user=instance.user,
        action='comment_delete',
        details=f"Deleted comment #{instance.id}",
        ip_address=None
    )

@receiver(post_save, sender=Reaction)
def log_reaction_add(sender, instance, created, **kwargs):
    """Log reaction addition"""
    if created:
        UserLog.objects.create(
            user=instance.user,
            action='reaction_add',
            details=f"Reacted with {instance.emoji} to shoutout #{instance.shoutout.id}",
            ip_address=None
        )

@receiver(post_delete, sender=Reaction)
def log_reaction_remove(sender, instance, **kwargs):
    """Log reaction removal"""
    UserLog.objects.create(
        user=instance.user,
        action='reaction_remove',
        details=f"Removed reaction from shoutout #{instance.shoutout.id}",
        ip_address=None
    )

@receiver(post_save, sender=PrivateMessage)
def log_message_send(sender, instance, created, **kwargs):
    """Log message sending"""
    if created:
        UserLog.objects.create(
            user=instance.sender,
            action='message_send',
            details=f"Sent message to {instance.recipient.username}",
            ip_address=None
        )

@receiver(post_save, sender=Report)
def log_report_create(sender, instance, created, **kwargs):
    """Log report creation"""
    if created:
        UserLog.objects.create(
            user=instance.reported_by,
            action='report_create',
            details=f"Reported shoutout #{instance.shoutout.id} for {instance.get_reason_display()}",
            ip_address=None
        )

# Middleware to track user activities
from django.utils.deprecation import MiddlewareMixin
import threading

_thread_locals = threading.local()

def get_current_request():
    """Get current request from thread locals"""
    return getattr(_thread_locals, 'request', None)

class UserLogMiddleware(MiddlewareMixin):
    """Middleware to track user activities"""
    
    def process_request(self, request):
        _thread_locals.request = request
        return None
    
    def process_response(self, request, response):
        if hasattr(_thread_locals, 'request'):
            del _thread_locals.request
        return response            


# shoutouts/signals.py
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
from datetime import timedelta
from .models import Reaction, Comment, Notification,ShoutOut,User
from django.db.models.signals import m2m_changed
from django.dispatch import receiver

@receiver(post_save, sender=Reaction)
def create_reaction_notification(sender, instance, created, **kwargs):
    """Create notification when someone reacts to a shoutout"""
    if created:  # Only for new reactions, not updates
        try:
            # Don't notify if user reacts to their own shoutout
            if instance.shoutout.sender != instance.user:
                # Prevent duplicate notifications within 5 minutes
                existing = Notification.objects.filter(
                    user=instance.shoutout.sender,
                    sender=instance.user,
                    notification_type='reaction',
                    shoutout=instance.shoutout,
                    created_at__gte=timezone.now() - timedelta(minutes=5)
                ).exists()
                
                if not existing:
                    Notification.objects.create(
                        user=instance.shoutout.sender,
                        sender=instance.user,
                        notification_type='reaction',
                        message=f"{instance.user.username} reacted with {instance.emoji} to your shoutout",
                        shoutout=instance.shoutout
                    )
        except Exception as e:
            print(f"Error in reaction notification signal: {e}")

@receiver(post_save, sender=Comment)
def create_comment_notification(sender, instance, created, **kwargs):
    """Create notification when someone comments on a shoutout"""
    if created:  # Only for new comments
        try:
            # Don't notify if user comments on their own shoutout
            if instance.shoutout.sender != instance.user:
                # Prevent duplicate notifications within 5 minutes
                existing = Notification.objects.filter(
                    user=instance.shoutout.sender,
                    sender=instance.user,
                    notification_type='comment',
                    shoutout=instance.shoutout,
                    created_at__gte=timezone.now() - timedelta(minutes=5)
                ).exists()
                
                if not existing:
                    Notification.objects.create(
                        user=instance.shoutout.sender,
                        sender=instance.user,
                        notification_type='comment',
                        message=f"{instance.user.username} commented on your shoutout",
                        shoutout=instance.shoutout
                    )
        except Exception as e:
            print(f"Error in comment notification signal: {e}")
# In signals.py


def create_shoutout_notifications(sender, instance, action, pk_set, **kwargs):
    """Create notifications when shoutout recipients are added"""
    if action == "post_add":  # Only after recipients are added
        try:
            for user_id in pk_set:
                recipient = User.objects.get(id=user_id)
                # Don't notify if user sends shoutout to self
                if instance.sender != recipient:
                    # Prevent duplicate notifications
                    existing = Notification.objects.filter(
                        user=recipient,
                        sender=instance.sender,
                        notification_type='shoutout',
                        shoutout=instance,
                        created_at__gte=timezone.now() - timedelta(minutes=5)
                    ).exists()
                    
                    if not existing:
                        Notification.objects.create(
                            user=recipient,
                            sender=instance.sender,
                            notification_type='shoutout',
                            message=f"{instance.sender.username} sent you a shoutout",
                            shoutout=instance
                        )
        except Exception as e:
            print(f"Error in shoutout notification signal: {e}")  
# shoutouts/signals.py
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.core.mail import send_mail
from django.conf import settings
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.utils import timezone
from .models import Report, Notification, AdminLog

@receiver(pre_save, sender=Report)
def store_original_status(sender, instance, **kwargs):
    """Store original status before saving"""
    if instance.pk:
        try:
            original = Report.objects.get(pk=instance.pk)
            instance.__original_status = original.status
        except Report.DoesNotExist:
            instance.__original_status = None
    else:
        instance.__original_status = None

@receiver(post_save, sender=Report)
def handle_report_status_change(sender, instance, created, **kwargs):
    """
    Handle report status changes and send notifications
    """
    if created:
        # New report - notify admins
        print(f"[DEBUG] New report created: #{instance.id}")
        notify_admins_new_report(instance)
    else:
        # Existing report - check if status changed
        original_status = getattr(instance, '__original_status', None)
        
        if original_status is not None and original_status != instance.status:
            print(f"[DEBUG] Report #{instance.id} status changed: {original_status} -> {instance.status}")
            
            # Create in-app notification
            create_report_notification(instance, original_status)
            
            # Send email notification
            if instance.reported_by.email:
                print(f"[DEBUG] Sending email to: {instance.reported_by.email}")
                send_report_status_email(instance, original_status)
            else:
                print(f"[DEBUG] No email for user: {instance.reported_by.username}")
            
            # Log admin action if reviewed_by is set
            if instance.reviewed_by:
                log_admin_action(instance, original_status)

def create_report_notification(report, old_status):
    """Create in-app notification for report status change"""
    try:
        status_display = report.get_status_display()
        
        Notification.objects.create(
            user=report.reported_by,
            sender=report.reviewed_by,
            notification_type='report',
            message=f"Your report #{report.id} has been {status_display.lower()}",
            shoutout=report.shoutout,
            details=f"Status changed from {old_status} to {report.status}"
        )
        print(f"[DEBUG] Notification created for report #{report.id}")
    except Exception as e:
        print(f"[DEBUG] Error creating notification: {e}")

def send_report_status_email(report, old_status):
    """Send email notification for report status change"""
    try:
        # Prepare context for email template
        context = {
            'report': report,
            'user': report.reported_by,
            'admin': report.reviewed_by,
            'old_status': old_status,
            'new_status': report.status,
            'site_url': getattr(settings, 'SITE_URL', 'http://localhost:8000'),
        }
        
        # Render HTML email
        html_message = render_to_string('emails/report_status_update.html', context)
        plain_message = strip_tags(html_message)
        
        subject = f"Report #{report.id} Status Update - BragBoard"
        
        # Send email
        send_mail(
            subject=subject,
            message=plain_message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[report.reported_by.email],
            html_message=html_message,
            fail_silently=False,  # Set to True in production
        )
        
        print(f"[DEBUG] Email sent successfully to {report.reported_by.email}")
        
    except Exception as e:
        print(f"[DEBUG] Error sending email: {e}")

def notify_admins_new_report(report):
    """Notify admins about new reports"""
    try:
        from .models import User
        admins = User.objects.filter(role='admin', is_active=True)
        
        for admin in admins:
            Notification.objects.create(
                user=admin,
                sender=report.reported_by,
                notification_type='report',
                message=f"New report #{report.id} submitted",
                shoutout=report.shoutout,
                details=f"Reason: {report.get_reason_display()}"
            )
        print(f"[DEBUG] Notified {admins.count()} admins about new report")
    except Exception as e:
        print(f"[DEBUG] Error notifying admins: {e}")

def log_admin_action(report, old_status):
    """Log admin action for report status change"""
    try:
        # Determine action type
        if report.status == 'resolved':
            action = 'resolve_report'
        elif report.status == 'dismissed':
            action = 'dismiss_report'
        elif report.status == 'reviewed':
            action = 'edit'
        else:
            action = 'edit'
        
        # Create admin log
        AdminLog.objects.create(
            admin=report.reviewed_by,
            action=action,
            target_type='report',
            target_id=report.id,
            details=f"Changed status from {old_status} to {report.status}",
            ip_address=None  # You can add IP tracking if needed
        )
        print(f"[DEBUG] Admin action logged: {action}")
    except Exception as e:
        print(f"[DEBUG] Error logging admin action: {e}")   
# shoutouts/signals.py
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
from .models import Report, Notification, User

@receiver(post_save, sender=Report)
def notify_admins_on_new_report(sender, instance, created, **kwargs):
    """
    Send notifications to all admins when a new report is created
    """
    if created:
        try:
            # Get all active admin users
            admins = User.objects.filter(
                role='admin', 
                is_active=True
            ).exclude(id=instance.reported_by.id)  # Don't notify if admin reported themselves
            
            print(f"[DEBUG] Notifying {admins.count()} admins about new report #{instance.id}")
            
            # Create notification for each admin
            for admin in admins:
                Notification.objects.create(
                    user=admin,
                    sender=instance.reported_by,
                    notification_type='report',
                    message=f"New report #{instance.id} submitted",
                    shoutout=instance.shoutout
                )
                print(f"[DEBUG] Notification sent to admin: {admin.email}")
            
            # Also create notification for the reporter (optional)
            Notification.objects.create(
                user=instance.reported_by,
                sender=instance.reported_by,  # Or system
                notification_type='report',
                message=f"Your report #{instance.id} has been submitted",
                shoutout=instance.shoutout
            )
            print(f"[DEBUG] Notification sent to reporter: {instance.reported_by.email}")
            
        except Exception as e:
            print(f"[DEBUG] Error sending notifications: {e}")        

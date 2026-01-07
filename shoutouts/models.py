from django.db import models

# Create your models here.
from django.db import models
from accounts.models import User

class ShoutOut(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sent_shoutouts")
    message = models.TextField()
    image = models.ImageField(upload_to="shoutout_images/", blank=True, null=True)  # 💛 OPTIONAL IMAGE
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.sender.username} → {self.message[:30]}"
class Reaction(models.Model):
    shoutout = models.ForeignKey(ShoutOut, on_delete=models.CASCADE, related_name="reactions")
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    emoji = models.CharField(max_length=10)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("shoutout", "user", "emoji")    # toggle per emoji per user

class Comment(models.Model):
    shoutout = models.ForeignKey(ShoutOut, on_delete=models.CASCADE, related_name="comments")
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    text = models.TextField()
    parent = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        related_name='replies',
        on_delete=models.CASCADE
    )
    created_at = models.DateTimeField(auto_now_add=True)
    edited_at = models.DateTimeField(null=True, blank=True)
    is_deleted = models.BooleanField(default=False) 
    @property
    def like_count(self):
        return self.likes.count()
    
    @property
    def liked_by_user(self, user):
        if not user.is_authenticated:
            return False
        return self.likes.filter(user=user).exists()

    def __str__(self):
        return f"{self.user.username}: {self.text[:20]}"  


class ShoutOutRecipient(models.Model):
    shoutout = models.ForeignKey(ShoutOut, on_delete=models.CASCADE, related_name="recipients")
    recipient = models.ForeignKey(User, on_delete=models.CASCADE)

    def __str__(self):
        return f"{self.shoutout.id} → {self.recipient.email}"
# In your models.py
class CommentLike(models.Model):
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, related_name="likes")
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("comment", "user")  # One like per user per comment

    def __str__(self):
        return f"{self.user.username} liked comment {self.comment.id}"
#notification 
# models.py
from django.db import models
from django.conf import settings  # Import settings
from django.utils import timezone
import uuid

class Notification(models.Model):
    """Model for user notifications"""
    NOTIFICATION_TYPES = (
        ('reaction', 'Reaction to your shoutout'),
        ('shoutout', 'Shoutout sent to you'),
        ('comment', 'Comment on your shoutout'),
        ('follow', 'New follower'),
        ('message', 'New message'),
        ('report', 'Report Update'),
            # Add this
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')  # Use settings.AUTH_USER_MODEL
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_notifications', null=True)  # Use settings.AUTH_USER_MODEL
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES)
    message = models.TextField()
    shoutout = models.ForeignKey('ShoutOut', on_delete=models.CASCADE, null=True, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    details = models.TextField(blank=True, null=True, help_text="Additional details about the notification")
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.get_notification_type_display()} for {self.user.username}"
    
    @property
    def time_ago(self):
        """Return human-readable time difference"""
        now = timezone.now()
        diff = now - self.created_at
        
        if diff.days > 0:
            if diff.days == 1:
                return "Yesterday"
            elif diff.days < 7:
                return f"{diff.days} days ago"
            else:
                return self.created_at.strftime("%b %d")
        elif diff.seconds < 60:
            return "Just now"
        elif diff.seconds < 3600:
            minutes = diff.seconds // 60
            return f"{minutes}m ago"
        else:
            hours = diff.seconds // 3600
            return f"{hours}h ago"

# models.py - Updated with new message types
from django.db import models
from django.contrib.auth import get_user_model
import uuid
from django.utils import timezone
from django.core.validators import FileExtensionValidator

User = get_user_model()

class PrivateMessage(models.Model):
    """Model for private messages between users"""
    MESSAGE_TYPES = (
        ('text', 'Text Message'),
        ('image', 'Image'),
        ('voice', 'Voice Message'),
        ('like', 'Like'),
        ('file', 'File'),
        ('sticker', 'Sticker'),
        ('gif', 'GIF'),
        ('location', 'Location'),
        ('contact', 'Contact'),
        ('reply', 'Reply'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_messages')
    message_type = models.CharField(max_length=10, choices=MESSAGE_TYPES, default='text')
    message = models.TextField(blank=True)
    image = models.ImageField(upload_to='private_messages/images/', null=True, blank=True)
    voice_message = models.FileField(
        upload_to='voice_messages/', 
        null=True, 
        blank=True,
        validators=[FileExtensionValidator(['mp3', 'wav', 'ogg', 'webm'])]
    )
    file = models.FileField(
        upload_to='private_messages/files/', 
        null=True, 
        blank=True,
        validators=[FileExtensionValidator(['pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'txt', 'zip', 'rar'])]
    )
    sticker = models.CharField(max_length=100, blank=True, null=True)  # Sticker code or URL
    gif_url = models.URLField(blank=True, null=True)  # GIF URL
    location_lat = models.FloatField(null=True, blank=True)
    location_lng = models.FloatField(null=True, blank=True)
    location_name = models.CharField(max_length=200, blank=True, null=True)
    contact_info = models.JSONField(null=True, blank=True)  # Store contact as JSON
    reply_to = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='replies')
    is_read = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_liked = models.BooleanField(default=False)
    
    class Meta:
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['sender', 'recipient', 'created_at']),
            models.Index(fields=['is_read']),
        ]
    
    def __str__(self):
        return f"{self.get_message_type_display()} from {self.sender.username} to {self.recipient.username}"
    
    def delete(self, *args, **kwargs):
        """Soft delete - mark as deleted instead of removing"""
        self.is_deleted = True
        self.message = "This message was deleted"
        self.save()
    
    @property
    def time_ago(self):
        """Return human-readable time difference"""
        now = timezone.now()
        diff = now - self.created_at
        
        if diff.days > 365:
            years = diff.days // 365
            return f"{years}y"
        elif diff.days > 30:
            months = diff.days // 30
            return f"{months}mo"
        elif diff.days > 7:
            weeks = diff.days // 7
            return f"{weeks}w"
        elif diff.days > 0:
            return f"{diff.days}d"
        elif diff.seconds < 60:
            return "Just now"
        elif diff.seconds < 3600:
            minutes = diff.seconds // 60
            return f"{minutes}m"
        else:
            hours = diff.seconds // 3600
            return f"{hours}h"
    
    @property
    def display_time(self):
        """Display time in chat format"""
        return self.created_at.strftime("%I:%M %p").lower()
    
    @property
    def file_name(self):
        """Get filename from file field"""
        if self.file:
            return self.file.name.split('/')[-1]
        return None
    
    @property
    def file_size(self):
        """Get file size in human readable format"""
        if self.file:
            size = self.file.size
            if size < 1024:
                return f"{size} B"
            elif size < 1024 * 1024:
                return f"{size / 1024:.1f} KB"
            else:
                return f"{size / (1024 * 1024):.1f} MB"
        return None
    @property
    def is_liked_by(self, user):
        """Check if specific user has liked this message"""
        return self.likes.filter(user=user).exists()

class MessageLike(models.Model):
    """Track likes on messages"""
    message = models.ForeignKey(PrivateMessage, on_delete=models.CASCADE, related_name='likes')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['message', 'user']
        ordering = ['-created_at']

class MessageReaction(models.Model):
    """Emoji reactions to messages"""
    REACTION_CHOICES = (
        ('❤️', 'Heart'),
        ('😆', 'Laugh'),
        ('😮', 'Wow'),
        ('😢', 'Sad'),
        ('😠', 'Angry'),
        ('👍', 'Thumbs Up'),
        ('👎', 'Thumbs Down'),
    )
    
    message = models.ForeignKey(PrivateMessage, on_delete=models.CASCADE, related_name='reactions')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    reaction = models.CharField(max_length=5, choices=REACTION_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['message', 'user', 'reaction']
    
    def __str__(self):
        return f"{self.reaction} from {self.user.username}"

class CallLog(models.Model):
    """Log of voice and video calls"""
    CALL_TYPES = (
        ('voice', 'Voice Call'),
        ('video', 'Video Call'),
    )
    
    CALL_STATUS = (
        ('missed', 'Missed'),
        ('answered', 'Answered'),
        ('rejected', 'Rejected'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    caller = models.ForeignKey(User, on_delete=models.CASCADE, related_name='outgoing_calls')
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='incoming_calls')
    call_type = models.CharField(max_length=10, choices=CALL_TYPES)
    status = models.CharField(max_length=10, choices=CALL_STATUS)
    duration = models.IntegerField(default=0)  # Duration in seconds
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-started_at']
    
    def __str__(self):
        return f"{self.get_call_type_display()} from {self.caller.username} to {self.receiver.username}"

class StickerPack(models.Model):
    """Sticker packs for messaging"""
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    is_free = models.BooleanField(default=True)
    price = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.name

class Sticker(models.Model):
    """Individual stickers"""
    pack = models.ForeignKey(StickerPack, on_delete=models.CASCADE, related_name='stickers')
    name = models.CharField(max_length=100)
    image = models.ImageField(upload_to='stickers/')
    code = models.CharField(max_length=50, unique=True)
    
    def __str__(self):
        return f"{self.name} - {self.pack.name}"

#debuggg
# # models.py - Add signals
from django.db.models.signals import post_save
from django.dispatch import receiver

@receiver(post_save, sender=Reaction)
def create_reaction_notification_signal(sender, instance, created, **kwargs):
    """Automatically create notification when reaction is created"""
    if created:
        print(f"\n[DEBUG] Reaction created: {instance.emoji} by {instance.user.username}")
        print(f"[DEBUG] Creating notification for shoutout sender: {instance.shoutout.sender.username}")
        
        # Don't notify if user reacts to their own shoutout
        if instance.user != instance.shoutout.sender:
            try:
                Notification.objects.create(
                    user=instance.shoutout.sender,
                    sender=instance.user,
                    notification_type='reaction',
                    message=f"{instance.user.username} reacted with {instance.emoji} to your shoutout",
                    shoutout=instance.shoutout
                )
                print(f"[DEBUG] ✅ Notification created successfully!")
            except Exception as e:
                print(f"[DEBUG] ❌ Error creating notification: {e}")
        else:
            print(f"[DEBUG] Skipping notification (user reacted to own shoutout)")

@receiver(post_save, sender=ShoutOut)
def create_shoutout_notifications_signal(sender, instance, created, **kwargs):
    """Automatically create notifications when shoutout is created"""
    if created:
        print(f"\n[DEBUG] ShoutOut created by {instance.sender.username}")
        print(f"[DEBUG] Recipients: {[r.username for r in instance.recipients.all()]}")
        
        for recipient in instance.recipients.all():
            if instance.sender != recipient:
                try:
                    Notification.objects.create(
                        user=recipient,
                        sender=instance.sender,
                        notification_type='shoutout',
                        message=f"{instance.sender.username} sent you a shoutout",
                        shoutout=instance
                    )
                    print(f"[DEBUG] ✅ Notification created for {recipient.username}")
                except Exception as e:
                    print(f"[DEBUG] ❌ Error creating notification for {recipient.username}: {e}")        
# shoutouts/models.py - Add these models at the end

class Report(models.Model):
    """Model for reported shoutouts"""
    REPORT_REASONS = (
        ('inappropriate', 'Inappropriate Content'),
        ('spam', 'Spam'),
        ('harassment', 'Harassment'),
        ('other', 'Other'),
    )
    
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('reviewed', 'Reviewed'),
        ('resolved', 'Resolved'),
        ('dismissed', 'Dismissed'),
    )
    
    shoutout = models.ForeignKey(ShoutOut, on_delete=models.CASCADE, related_name='reports')
    reported_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='filed_reports')
    reason = models.CharField(max_length=50, choices=REPORT_REASONS)
    details = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_reports')
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    # Add this field to track previous status
    _previous_status = None
    
    class Meta:
        ordering = ['-created_at']
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Store the initial status when object is loaded
        self._previous_status = self.status
    
    def __str__(self):
        return f"Report on ShoutOut #{self.shoutout.id} by {self.reported_by.username}"
    
    # Add this property to check if status changed
    @property
    def status_changed(self):
        """Check if status has changed from previous value"""
        return self._previous_status != self.status
    
    def save(self, *args, **kwargs):
        """Override save to track status changes"""
        # Check if status is changing
        if self.pk:
            try:
                old_instance = Report.objects.get(pk=self.pk)
                self._previous_status = old_instance.status
            except Report.DoesNotExist:
                pass
        
        super().save(*args, **kwargs)
        # Update the stored previous status
        self._previous_status = self.status
    
    # Helper methods
    def get_admin_actions(self):
        """Get all admin actions related to this report"""
        from .models import AdminLog  # Import here to avoid circular import
        return AdminLog.objects.filter(
            target_type='report',
            target_id=self.id
        ).select_related('admin').order_by('-timestamp')
    
    def get_resolution_time(self):
        """Calculate how long it took to resolve the report"""
        if self.resolved_at and self.created_at:
            return self.resolved_at - self.created_at
        return None

class AdminLog(models.Model):
    """Log admin actions"""
    ACTION_CHOICES = (
        ('delete', 'Delete'),
        ('edit', 'Edit'),
        ('ban', 'Ban User'),
        ('unban', 'Unban User'),
        ('resolve_report', 'Resolve Report'),
        ('dismiss_report', 'Dismiss Report'),  # Add this
        ('feature', 'Feature Content'),
        ('unfeature', 'Unfeature Content'),
    )
    
    TARGET_TYPES = (
        ('user', 'User'),
        ('shoutout', 'ShoutOut'),
        ('comment', 'Comment'),
        ('report', 'Report'),
        ('message', 'Message'),  # Add this if needed
    )
    
    admin = models.ForeignKey(User, on_delete=models.CASCADE, related_name='admin_actions')
    action = models.CharField(max_length=50, choices=ACTION_CHOICES)
    target_type = models.CharField(max_length=20, choices=TARGET_TYPES)
    target_id = models.IntegerField()
    details = models.TextField(blank=True, null=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['target_type', 'target_id']),
            models.Index(fields=['admin', 'timestamp']),
        ]
    
    def __str__(self):
        return f"{self.admin.username} {self.action} {self.target_type} #{self.target_id}"
    
    def get_target_object(self):
        """Get the target object based on target_type"""
        if self.target_type == 'user':
            from .models import User
            return User.objects.filter(id=self.target_id).first()
        elif self.target_type == 'shoutout':
            from .models import ShoutOut
            return ShoutOut.objects.filter(id=self.target_id).first()
        elif self.target_type == 'comment':
            from .models import Comment
            return Comment.objects.filter(id=self.target_id).first()
        elif self.target_type == 'report':
            from .models import Report
            return Report.objects.filter(id=self.target_id).first()
        return None

class Analytics(models.Model):
    """Daily analytics data"""
    date = models.DateField(unique=True)
    total_users = models.IntegerField(default=0)
    active_users = models.IntegerField(default=0)
    new_shoutouts = models.IntegerField(default=0)
    total_shoutouts = models.IntegerField(default=0)
    total_comments = models.IntegerField(default=0)
    total_reactions = models.IntegerField(default=0)
    total_reports = models.IntegerField(default=0)
    user_engagement_rate = models.FloatField(default=0)
    most_active_department = models.CharField(max_length=100, blank=True)
    top_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    
    def __str__(self):
        return f"Analytics for {self.date}"

# Run migrations after adding these models
# python manage.py makemigrations
# python manage.py migrate   
# In models.py, update Notification model or add signal
from django.db.models.signals import post_save
from django.dispatch import receiver

@receiver(post_save, sender=Report)
def create_report_status_notification(sender, instance, **kwargs):
    """Create notification when report status changes"""
    # Check if status changed
    if instance.pk:
        try:
            old_instance = Report.objects.get(pk=instance.pk)
            if old_instance.status != instance.status:
                # Create notification for the reporter
                Notification.objects.create(
                    user=instance.reported_by,
                    sender=instance.reviewed_by,
                    notification_type='report',
                    message=f"Your report #{instance.id} has been {instance.get_status_display().lower()}",
                    shoutout=instance.shoutout,
                    details=f"Admin: {instance.reviewed_by.get_full_name() if instance.reviewed_by else 'System'}"
                )
        except Report.DoesNotExist:
            pass                 
# Add this to your models.py or signals.py
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.core.mail import send_mail
from django.conf import settings
from django.template.loader import render_to_string
from django.utils.html import strip_tags

@receiver(post_save, sender=Report)
def handle_report_status_change(sender, instance, created, **kwargs):
    """
    Handle report status changes and send notifications
    """
    if created:
        # New report created - notify admins (optional)
        notify_admins_new_report(instance)
    else:
        # Report updated - check if status changed
        if instance.status_changed:
            # Create notification for the reporter
            create_report_notification(instance)
            
            # Send email notification
            send_report_status_email(instance)
            
            # Log the status change
            if instance.reviewed_by:
                from .models import AdminLog
                action = 'resolve_report' if instance.status == 'resolved' else 'dismiss_report' if instance.status == 'dismissed' else 'edit'
                
                AdminLog.objects.create(
                    admin=instance.reviewed_by,
                    action=action,
                    target_type='report',
                    target_id=instance.id,
                    details=f"Changed status to {instance.get_status_display()}",
                    ip_address=None  # You can add IP tracking if needed
                )

def create_report_notification(report):
    """Create in-app notification for report status change"""
    from .models import Notification
    
    status_display = report.get_status_display()
    
    Notification.objects.create(
        user=report.reported_by,
        sender=report.reviewed_by,
        notification_type='report',
        message=f"Your report #{report.id} has been {status_display.lower()}",
        shoutout=report.shoutout,
        details=f"Status: {status_display}"
    )

def send_report_status_email(report):
    """Send email notification for report status change"""
    if not report.reported_by.email:
        return
    
    subject = f"Report #{report.id} Status Update - BragBoard"
    
    # HTML email template
    html_message = render_to_string('emails/report_status_update.html', {
        'report': report,
        'user': report.reported_by,
        'admin': report.reviewed_by,
    })
    
    plain_message = strip_tags(html_message)
    
    send_mail(
        subject=subject,
        message=plain_message,
        html_message=html_message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[report.reported_by.email],
        fail_silently=True,
    )

def notify_admins_new_report(report):
    """Notify admins about new reports (optional)"""
    from .models import User
    
    admins = User.objects.filter(role='admin', is_active=True)
    
    for admin in admins:
        Notification.objects.create(
            user=admin,
            sender=report.reported_by,
            notification_type='report',
            message=f"New report submitted by {report.reported_by.username}",
            shoutout=report.shoutout,
            details=f"Reason: {report.get_reason_display()}"
        )  
#models ntigficatons   
# Add to your models.py
class UserLog(models.Model):
    """Log user activities"""
    ACTION_CHOICES = (
        ('login', 'Login'),
        ('logout', 'Logout'),
        ('shoutout_create', 'Create Shoutout'),
        ('shoutout_delete', 'Delete Shoutout'),
        ('comment_create', 'Create Comment'),
        ('comment_delete', 'Delete Comment'),
        ('reaction_add', 'Add Reaction'),
        ('reaction_remove', 'Remove Reaction'),
        ('message_send', 'Send Message'),
        ('message_delete', 'Delete Message'),
        ('profile_update', 'Update Profile'),
        ('report_create', 'Create Report'),
        ('password_change', 'Change Password'),
        ('other', 'Other Activity'),
    )
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='user_logs')
    action = models.CharField(max_length=50, choices=ACTION_CHOICES)
    details = models.TextField(blank=True, null=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True, null=True)
    session_key = models.CharField(max_length=40, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'created_at']),
            models.Index(fields=['action', 'created_at']),
        ]
    
    def __str__(self):
        return f"{self.user.username} - {self.get_action_display()} - {self.created_at}"           
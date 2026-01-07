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



# models.py
# shoutouts/models.py
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

# Add these models at the end of your existing models.py file

class Notification(models.Model):
    NOTIFICATION_TYPES = (
        ('reaction', 'Reaction'),
        ('shoutout', 'Shoutout'),
        ('comment', 'Comment'),
        ('message', 'Message'),
        ('follow', 'Follow'),
    )
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES)
    title = models.CharField(max_length=100)
    message = models.TextField()
    related_id = models.IntegerField(null=True, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.notification_type} notification for {self.user.username}"


class PrivateMessage(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_messages')
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Message from {self.sender.username} to {self.receiver.username}"


class MessageThread(models.Model):
    participants = models.ManyToManyField(User, related_name='message_threads')
    last_message = models.ForeignKey(PrivateMessage, on_delete=models.SET_NULL, null=True, blank=True, related_name='thread_last_message')
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-updated_at']
    
    def __str__(self):
        participant_names = ', '.join([user.username for user in self.participants.all()])
        return f"Thread: {participant_names}"
    
    def get_other_user(self, current_user):
        """Get the other user in the thread"""
        return self.participants.exclude(id=current_user.id).first()
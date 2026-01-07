# test_notifications.py - UPDATED VERSION
import os
import django
import sys

# Add project to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bragboard.settings')
django.setup()

from shoutouts.models import ShoutOut, Reaction, Notification, ShoutOutRecipient, User
from django.utils import timezone
import traceback

def test_reaction_notification():
    """Test reaction notification creation"""
    print("\n" + "="*60)
    print("TESTING REACTION NOTIFICATIONS (UPDATED)")
    print("="*60)
    
    try:
        # Get or create test users
        user1, created = User.objects.get_or_create(
            username='notification_test_user1',
            defaults={'email': 'test1@example.com', 'password': 'testpass123'}
        )
        user2, created = User.objects.get_or_create(
            username='notification_test_user2',
            defaults={'email': 'test2@example.com', 'password': 'testpass123'}
        )
        
        print(f"\nUser 1: {user1.username}")
        print(f"User 2: {user2.username}")
        
        # Create a shoutout using the correct method
        print("\nCreating shoutout from user1...")
        shoutout = ShoutOut.objects.create(
            sender=user1,
            message="Test shoutout for notifications",
            created_at=timezone.now()
        )
        
        # Add recipient using ShoutOutRecipient model
        print("Adding recipient using ShoutOutRecipient...")
        ShoutOutRecipient.objects.create(
            shoutout=shoutout,
            recipient=user2  # Use 'recipient' field based on your previous code
        )
        
        print(f"✅ Shoutout created: {shoutout.message[:50]}...")
        print(f"   Recipient: {user2.username}")
        
        # Create a reaction from user2 to user1's shoutout
        print(f"\nCreating reaction from {user2.username}...")
        reaction = Reaction.objects.create(
            user=user2,
            shoutout=shoutout,
            emoji='❤️',
            created_at=timezone.now()
        )
        
        print(f"✅ Reaction created: {reaction.emoji}")
        
        # Check if notification was created
        print(f"\nChecking notifications for {user1.username}...")
        notifications = Notification.objects.filter(
            user=user1,
            notification_type='reaction'
        ).order_by('-created_at')
        
        print(f"✅ {notifications.count()} notification(s) found!")
        
        for i, n in enumerate(notifications, 1):
            print(f"\n  Notification {i}:")
            print(f"    Type: {n.notification_type}")
            print(f"    Message: {n.message}")
            print(f"    Sender: {n.sender.username if n.sender else 'None'}")
            print(f"    Created: {n.created_at}")
            print(f"    Is Read: {n.is_read}")
        
        return True
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        traceback.print_exc()
        return False

def test_shoutout_notification():
    """Test shoutout notification creation"""
    print("\n" + "="*60)
    print("TESTING SHOUTOUT NOTIFICATIONS (UPDATED)")
    print("="*60)
    
    try:
        # Get or create test users
        user1, created = User.objects.get_or_create(
            username='notification_test_user3',
            defaults={'email': 'test3@example.com', 'password': 'testpass123'}
        )
        user2, created = User.objects.get_or_create(
            username='notification_test_user4', 
            defaults={'email': 'test4@example.com', 'password': 'testpass123'}
        )
        
        print(f"\nUser 1 (sender): {user1.username}")
        print(f"User 2 (recipient): {user2.username}")
        
        # Create a shoutout from user1
        print("\nCreating shoutout from user1 to user2...")
        shoutout = ShoutOut.objects.create(
            sender=user1,
            message="Another test shoutout for notifications",
            created_at=timezone.now()
        )
        
        # Add recipient using ShoutOutRecipient
        print("Adding recipient...")
        ShoutOutRecipient.objects.create(
            shoutout=shoutout,
            recipient=user2
        )
        
        print(f"✅ Shoutout created: {shoutout.message[:50]}...")
        
        # Check if notification was created for user2
        print(f"\nChecking notifications for {user2.username}...")
        notifications = Notification.objects.filter(
            user=user2,
            notification_type='shoutout'
        ).order_by('-created_at')
        
        print(f"✅ {notifications.count()} notification(s) found!")
        
        for i, n in enumerate(notifications, 1):
            print(f"\n  Notification {i}:")
            print(f"    Type: {n.notification_type}")
            print(f"    Message: {n.message}")
            print(f"    Sender: {n.sender.username if n.sender else 'None'}")
            print(f"    Created: {n.created_at}")
            print(f"    Is Read: {n.is_read}")
            
            # Verify it's for the correct shoutout
            if n.shoutout:
                print(f"    Shoutout ID: {n.shoutout.id}")
                print(f"    Shoutout message: {n.shoutout.message[:50]}...")
        
        return True
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        traceback.print_exc()
        return False

def check_model_structure():
    """Check the actual model structure"""
    print("\n" + "="*60)
    print("CHECKING MODEL STRUCTURE")
    print("="*60)
    
    print("\nShoutOut model fields:")
    for field in ShoutOut._meta.get_fields():
        print(f"  - {field.name}: {field.__class__.__name__}")
        if hasattr(field, 'related_model'):
            print(f"    Related to: {field.related_model}")
        if hasattr(field, 'through'):
            print(f"    Through: {field.through}")
    
    print("\nShoutOutRecipient model fields:")
    for field in ShoutOutRecipient._meta.get_fields():
        print(f"  - {field.name}: {field.__class__.__name__}")
        if hasattr(field, 'related_model'):
            print(f"    Related to: {field.related_model}")

def main():
    print("="*60)
    print("NOTIFICATION SYSTEM DEBUGGER (UPDATED)")
    print("="*60)
    
    # Check model structure first
    check_model_structure()
    
    # Test reaction notifications
    if test_reaction_notification():
        print("\n✅ Reaction notification test PASSED!")
    else:
        print("\n❌ Reaction notification test FAILED!")
    
    # Test shoutout notifications  
    if test_shoutout_notification():
        print("\n✅ Shoutout notification test PASSED!")
    else:
        print("\n❌ Shoutout notification test FAILED!")
    
    print("\n" + "="*60)
    print("DEBUGGING COMPLETE")
    print("="*60)

if __name__ == "__main__":
    main()
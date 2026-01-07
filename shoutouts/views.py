from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponseForbidden
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator
from django.utils import timezone
from django.db import models 

from accounts.models import User
from .models import ShoutOut, ShoutOutRecipient, Reaction, Comment
from .forms import ShoutOutForm
import json






from django.contrib import messages  # Add this import
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from .forms import ShoutOutForm
from .models import ShoutOut, ShoutOutRecipient, Notification
from django.contrib.auth import get_user_model

User = get_user_model()

@login_required
def create_shoutout(request):
    if request.user.role != "employee":
        messages.error(request, "Only employees can post shout-outs.")
        return redirect("shoutout_feed")

    if request.method == "POST":
        form = ShoutOutForm(request.POST, request.FILES)
        if form.is_valid():
            shoutout = form.save(commit=False)
            shoutout.sender = request.user
            shoutout.save()

            # Save recipients
            for recipient in form.cleaned_data["recipients"]:
                ShoutOutRecipient.objects.create(shoutout=shoutout, recipient=recipient)
                
                # Create notification for each recipient
                if recipient != request.user:  # Don't notify if user sends to self
                    Notification.objects.create(
                        user=recipient,
                        sender=request.user,
                        notification_type='shoutout',
                        message=f"{request.user.username} sent you a shoutout",
                        shoutout=shoutout
                    )

            
            return redirect("dashboard")
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = ShoutOutForm()

    return render(request, "shoutouts/create_shoutout.html", {"form": form})


from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from accounts.models import User
from .models import ShoutOut, ShoutOutRecipient, Reaction, Comment
from .forms import ShoutOutForm

@login_required
def shoutout_feed(request,page=1):
    shoutouts = ShoutOut.objects.prefetch_related("reactions", "comments", "recipients").select_related("sender")

    # Filters
    sender = request.GET.get("sender")
    department = request.GET.get("department")

    if sender:
        shoutouts = shoutouts.filter(sender__id=sender)

    if department:
        shoutouts = shoutouts.filter(sender__department=department)

    # Reaction counts (CALCULATED IN PYTHON, NOT TEMPLATE)
    for s in shoutouts:
        s.likes = s.reactions.filter(emoji="👍").count()
        s.hearts = s.reactions.filter(emoji="❤️").count()
        s.party = s.reactions.filter(emoji="🎉").count()
        s.claps = s.reactions.filter(emoji="👏").count()

    context = {
        "shoutouts": shoutouts,
        "employees": User.objects.filter(role="employee"),
        "departments": User.objects.values_list("department", flat=True).distinct(),
    }
    return render(request, "shoutouts/shoutout_feed.html", context)



# views.py
# views.py
from django.shortcuts import render, get_object_or_404, redirect
from .forms import ShoutOutForm
from .models import ShoutOut

def edit_shoutout(request, shoutout_id):  # CHANGE: Use shoutout_id instead of id
    shoutout = get_object_or_404(ShoutOut, id=shoutout_id)
    
    # Check permission
    if shoutout.sender != request.user:
        messages.error(request, "You can only edit your own shoutouts.")
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = ShoutOutForm(request.POST, request.FILES, instance=shoutout)
        
        if form.is_valid():
            # Handle image removal
            if 'remove_image' in request.POST and shoutout.image:
                shoutout.image.delete(save=False)
                form.instance.image = None
            
            form.save()
            messages.success(request, "Shout-out updated successfully!")
            return redirect('dashboard')
    else:
        form = ShoutOutForm(instance=shoutout)
    
    context = {
        'shoutout': shoutout,
        'form': form,
    }
    return render(request, 'shoutouts/edit_shoutout.html', context)

@login_required
def delete_shoutout(request, id):
    shoutout = ShoutOut.objects.get(id=id)
    if shoutout.sender == request.user:
        shoutout.delete()
    return redirect("shoutout_feed")
@login_required
def add_reaction(request, shoutout_id, emoji):
    shoutout = get_object_or_404(ShoutOut, id=shoutout_id)

    # Check if a reaction already exists
    existing = Reaction.objects.filter(
        user=request.user,
        shoutout=shoutout,
        emoji=emoji
    ).first()
    create_reaction_notification(existing)

    if existing:
        existing.delete()   # REMOVE reaction
    else:
        Reaction.objects.create(
            user=request.user,
            shoutout=shoutout,
            emoji=emoji
        )   # ADD reaction

    return redirect("shoutout_feed")

from django.shortcuts import get_object_or_404

@login_required
def add_comment(request, shoutout_id):
    if request.method == "POST":
        text = request.POST.get("comment")
        parent_id = request.POST.get("parent_id")  # NEW
        
        shoutout = get_object_or_404(ShoutOut, id=shoutout_id)
        
        parent_comment = None
        if parent_id:
            parent_comment = Comment.objects.get(id=parent_id)

        Comment.objects.create(
            shoutout=shoutout,
            user=request.user,
            text=text,
            parent=parent_comment
        )
        
        return redirect("shoutout_feed")

from django.db.models import Count
import json


def normalize_emoji(e):
    """Fixes emoji mismatch by removing FE0F variation selector."""
    if not e:
        return e
    return e.replace("\ufe0f", "")  # normalize ❤️ to ❤


# Add at top of file if not present
from django.db.models import Count
import json

@login_required
def toggle_reaction_ajax(request, id):
    user = request.user
    shout = get_object_or_404(ShoutOut, id=id)

    data = json.loads(request.body.decode() or "{}")
    emoji = data.get("emoji")
    if not emoji:
        return JsonResponse({"ok": False, "error": "Missing emoji"}, status=400)

    # Toggle reaction
    existing = Reaction.objects.filter(shoutout=shout, user=user, emoji=emoji).first()
    if existing:
        existing.delete()
        action = "removed"
    else:
        Reaction.objects.create(shoutout=shout, user=user, emoji=emoji)
        action = "added"

    # Compute counts for present emojis
    counts_qs = Reaction.objects.filter(shoutout=shout).values("emoji").annotate(count=Count("id"))
    counts_dict = {item["emoji"]: item["count"] for item in counts_qs}

    # Ensure all tracked emojis exist with 0 default if absent
    tracked = ["👍", "❤️", "🎉", "👏"]   # adjust list to the emojis you support
    for emo in tracked:
        counts_dict.setdefault(emo, 0)

    # Optionally send reactors lists too (useful)
    reactors = {}
    for emo in tracked:
        reactors[emo] = list(
            Reaction.objects.filter(shoutout=shout, emoji=emo)
            .select_related("user")
            .values_list("user__username", flat=True)
        )
        

    return JsonResponse({
        "ok": True,
        "action": action,
        "emoji": emoji,
        "counts": counts_dict,
        "reactors": reactors,
    })


@login_required
@require_POST
def add_comment_ajax(request, id):
    user = request.user
    shout = get_object_or_404(ShoutOut, id=id)

    text = request.POST.get("text", "").strip()
    parent_id = request.POST.get("parent_id")

    if not text:
        return JsonResponse({"ok": False, "error": "Empty comment"}, status=400)

    parent = None
    if parent_id:
        parent = get_object_or_404(Comment, id=parent_id)

    comment = Comment.objects.create(
        shoutout=shout,
        user=user,
        text=text,
        parent=parent
    )

    html = render(request, "shoutouts/partials/comment_item.html", {
        "c": comment,
        "level": 20 if parent else 0
    }).content.decode()

    return JsonResponse({
        "ok": True,
        "comment_html": html,
        "comment_id": comment.id
    })

@login_required
@require_POST
def edit_comment_ajax(request, id):
    user = request.user
    comment = get_object_or_404(Comment, id=id)  # ❌ removed is_deleted

    if comment.user != user:
        return HttpResponseForbidden()

    text = request.POST.get("text", "").strip()
    if not text:
        return JsonResponse({"ok": False, "error": "Comment cannot be empty"}, status=400)

    comment.text = text
    comment.edited_at = timezone.now()
    comment.save()

    html = render_to_string("shoutouts/partials/comment_item.html", {"c": comment}, request=request)

    return JsonResponse({
        "ok": True,
        "comment_html": html,
        "edited_at": comment.edited_at.strftime("%Y-%m-%d %H:%M:%S"),
    })


@login_required
@require_POST
def delete_comment_ajax(request, id):
    user = request.user
    comment = get_object_or_404(Comment, id=id)
    # allow deletion by comment owner or shoutout sender
    if comment.user != user and comment.shoutout.sender != user:
        return HttpResponseForbidden()
    comment.is_deleted = True
    comment.save()
    return JsonResponse({"ok": True})
@login_required
def shoutout_feed_page(request, page=1):
    shoutouts = ShoutOut.objects.select_related("sender").prefetch_related("comments__user", "reactions")
    paginator = Paginator(shoutouts, 6)  # 6 per page
    try:
        page_obj = paginator.page(page)
    except:
        return JsonResponse({"ok": False, "error": "No more pages"}, status=404)

    html = render(request, "shoutouts/partials/shoutout_list.html", {"shoutouts": page_obj}).content.decode()
    return JsonResponse({"ok": True, "html": html, "has_next": page_obj.has_next()})

from django.http import JsonResponse

@login_required
def get_reactors(request, shoutout_id, emoji):
    reactions = Reaction.objects.filter(shoutout_id=shoutout_id, emoji=emoji)
    users = [r.user.username or r.user.email for r in reactions]
    return JsonResponse({"users": users})
from django.template.loader import render_to_string

@login_required
def ajax_load_comments(request, shoutout_id):
    shoutout = ShoutOut.objects.get(id=shoutout_id)
    
    html = render_to_string("shoutouts/partials/popup_comments.html", {
        "shoutout": shoutout
    })

    return JsonResponse({"html": html})

def normalize_emoji(e):
    return e.encode("utf-8").decode("utf-8").replace("\ufe0f", "")
@login_required
@require_POST
def add_reply_ajax(request, shout_id):
    user = request.user
    text = request.POST.get("text", "").strip()
    parent_id = request.POST.get("parent_id")

    if not text:
        return JsonResponse({"ok": False, "error": "Empty reply"}, status=400)

    parent = get_object_or_404(Comment, id=parent_id)
    shout = parent.shoutout

    reply = Comment.objects.create(
        user=user,
        shoutout=shout,
        parent=parent,
        text=text
    )

    html = render(request, "shoutouts/partials/comment_item.html", {"c": reply, "level": 20}).content.decode()

    return JsonResponse({"ok": True, "html": html})
# In your Django views.py
from django.http import JsonResponse
from django.utils.timesince import timesince
from django.contrib.auth.decorators import login_required
from .models import ShoutOut, Comment  # Changed from Shoutout to ShoutOut
from django.shortcuts import get_object_or_404

from django.http import JsonResponse
from django.utils.timesince import timesince
from django.contrib.auth.decorators import login_required
from .models import ShoutOut, Comment
from django.shortcuts import get_object_or_404

@login_required
@login_required
def modal_shoutout_data(request, shoutout_id):
    """Get data for Instagram-style comment modal with nested replies and likes"""
    try:
        shoutout = get_object_or_404(ShoutOut, id=shoutout_id)
        
        # Get sender info
        sender = shoutout.sender
        
        # Get sender avatar
        sender_avatar = None
        if hasattr(sender, 'profile_image') and sender.profile_image:
            try:
                sender_avatar = request.build_absolute_uri(sender.profile_image.url)
            except:
                sender_avatar = None
        
        # Get image URL
        image_url = None
        if shoutout.image:
            try:
                image_url = request.build_absolute_uri(shoutout.image.url)
            except:
                image_url = None
        
        # Get comments with nested replies and likes
        def get_comment_data(comment, depth=0):
            """Recursively get comment data with replies and likes"""
            comment_avatar = None
            if hasattr(comment.user, 'profile_image') and comment.user.profile_image:
                try:
                    comment_avatar = request.build_absolute_uri(comment.user.profile_image.url)
                except:
                    comment_avatar = None
            
            # Check if current user liked this comment
            is_liked = False
            if hasattr(comment, 'likes'):
                is_liked = comment.likes.filter(user=request.user).exists()
            
            # Get likes count
            likes_count = comment.likes.count() if hasattr(comment, 'likes') else 0
            
            comment_data = {
                'id': comment.id,
                'user': comment.user.username or comment.user.email,
                'avatar': comment_avatar,
                'text': comment.text,
                'time_ago': timesince(comment.created_at) + ' ago',
                'is_editable': comment.user == request.user,
                'is_deletable': comment.user == request.user,
                'is_liked': is_liked,
                'likes_count': likes_count,
                'depth': depth,
                'parent_id': comment.parent.id if comment.parent else None,
                'replies': []
            }
            
            # Get replies recursively (max depth 3 to avoid infinite recursion)
            if depth < 3:
                replies = comment.replies.filter(is_deleted=False).order_by('created_at')
                for reply in replies:
                    reply_data = get_comment_data(reply, depth + 1)
                    comment_data['replies'].append(reply_data)
            
            return comment_data
        
        # Get top-level comments (comments without parent)
        top_comments = shoutout.comments.filter(parent=None, is_deleted=False).order_by('created_at')
        comments_data = []
        for comment in top_comments:
            comments_data.append(get_comment_data(comment, 0))
        
        data = {
            'ok': True,
            'id': shoutout.id,
            'sender_name': sender.username or sender.email,
            'sender_avatar': sender_avatar,
            'time_ago': timesince(shoutout.created_at) + ' ago',
            'image_url': image_url,
            'message': shoutout.message,
            'comments': comments_data,
            'total_comments': shoutout.comments.filter(is_deleted=False).count(),
            'user_can_edit': shoutout.sender == request.user,
            'user_can_delete': shoutout.sender == request.user,
        }
        
        return JsonResponse(data)
        
    except Exception as e:
        import traceback
        return JsonResponse({
            'ok': False,
            'error': str(e),
            'traceback': traceback.format_exc()
        })
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from .models import Comment, CommentLike


from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from .models import Comment, CommentLike
from django.shortcuts import get_object_or_404

@login_required
def toggle_comment_like(request, comment_id):
    """Toggle like/unlike for a comment"""
    try:
        comment = get_object_or_404(Comment, id=comment_id)
        
        # Check if user already liked this comment
        existing_like = CommentLike.objects.filter(comment=comment, user=request.user).first()
        
        if existing_like:
            # Unlike
            existing_like.delete()
            action = "unliked"
        else:
            # Like
            CommentLike.objects.create(comment=comment, user=request.user)
            action = "liked"
        
        # Get updated like count
        likes_count = comment.likes.count()
        
        return JsonResponse({
            'ok': True,
            'action': action,
            'likes_count': likes_count,
            'liked': action == 'liked'
        })
        
    except Exception as e:
        return JsonResponse({
            'ok': False,
            'error': str(e)
        })

@login_required
def get_comment_likes(request, comment_id):
    """Get users who liked a comment"""
    try:
        comment = get_object_or_404(Comment, id=comment_id)
        
        # Get users who liked this comment
        likes = comment.likes.select_related('user').order_by('-created_at')
        users = []
        
        for like in likes:
            users.append({
                'id': like.user.id,
                'username': like.user.username or like.user.email,
                'avatar': like.user.profile_image.url if hasattr(like.user, 'profile_image') and like.user.profile_image else None
            })
        
        return JsonResponse({
            'ok': True,
            'comment_id': comment_id,
            'users': users,
            'total_likes': len(users)
        })
        
    except Exception as e:
        return JsonResponse({
            'ok': False,
            'error': str(e)
        })

@login_required
def get_comment_likers(request, comment_id):
    """Get users who liked a comment"""
    try:
        comment = Comment.objects.get(id=comment_id)
        likers = comment.likes.select_related('user').all()
        
        likers_data = []
        for like in likers:
            likers_data.append({
                'id': like.user.id,
                'username': like.user.username or like.user.email,
                'avatar': like.user.profile_image.url if like.user.profile_image else None
            })
        
        return JsonResponse({
            'ok': True,
            'likers': likers_data,
            'total_likes': len(likers_data)
        })
        
    except Comment.DoesNotExist:
        return JsonResponse({'ok': False, 'error': 'Comment not found'})    
# accounts/views.py
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.utils import timezone
from django.contrib.auth import get_user_model

# import models from shoutouts app (adjust names if different)
from shoutouts.models import ShoutOut, Reaction, Comment

User = get_user_model()

# views.py
from django.db.models import ExpressionWrapper, IntegerField
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q, Sum, Case, When, IntegerField, Prefetch
from django.utils import timezone
from datetime import timedelta, datetime
from django.http import JsonResponse
from django.core.paginator import Paginator
from .models import ShoutOut, Reaction, Comment, ShoutOutRecipient, CommentLike
from accounts.models import User
from django.db.models import Count, Q, Prefetch, ExpressionWrapper, IntegerField, Max
from datetime import timedelta
from django.utils import timezone
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.db.models import Q
from .models import Notification, PrivateMessage, Reaction, ShoutOut, Comment
import json

@login_required
def dashboard(request):
    shoutouts = ShoutOut.objects.prefetch_related("reactions", "comments", "recipients").select_related("sender")
    user = request.user
    sender = request.GET.get("sender")
    department = request.GET.get("department")
    user_notifications = Notification.objects.filter(user=request.user).order_by('-created_at')
    unread_count = user_notifications.filter(is_read=False).count()
    

    if sender:
        shoutouts = shoutouts.filter(sender__id=sender)

    if department:
        shoutouts = shoutouts.filter(sender__department=department)
    # ===== 1. STATISTICS =====
    total_shoutouts_sent = ShoutOut.objects.filter(sender=user).count()
    total_shoutouts_received = ShoutOutRecipient.objects.filter(recipient=user).count()
    total_shoutouts = total_shoutouts_sent + total_shoutouts_received

    user_shoutouts = ShoutOut.objects.filter(sender=user)
    total_reactions = Reaction.objects.filter(shoutout__in=user_shoutouts).count()

    total_comments = Comment.objects.filter(
        shoutout__in=user_shoutouts,
        is_deleted=False
    ).count()

    user_comments = Comment.objects.filter(user=user, is_deleted=False)
    total_comment_likes = CommentLike.objects.filter(comment__in=user_comments).count()

    # ===== 2. USER RANK =====
    all_users = User.objects.filter(is_active=True).annotate(
        shoutout_count=Count('sent_shoutouts'),
        reaction_count=Count('sent_shoutouts__reactions'),
        comment_count=Count('sent_shoutouts__comments')
    ).order_by('-shoutout_count', '-reaction_count', '-comment_count')

    user_rank = None
    for index, u in enumerate(all_users, start=1):
        if u.id == user.id:
            user_rank = index
            break

    # ===== 3. RECENT ACTIVITY =====
    recent_activities = []
    week_ago = timezone.now() - timedelta(days=7)

    recent_user_shoutouts = ShoutOut.objects.filter(
        Q(sender=user) | Q(recipients__recipient=user),
        created_at__gte=week_ago
    ).order_by('-created_at')[:10]

    for shoutout in recent_user_shoutouts:
        if shoutout.sender == user:
            recipients = shoutout.recipients.all()[:3]
            names = ", ".join([r.recipient.username for r in recipients])
            if shoutout.recipients.count() > 3:
                names += f" and {shoutout.recipients.count() - 3} others"
            text = f"You shouted out {names}"
            icon = "📢"
        else:
            text = f"{shoutout.sender.username} shouted you out"
            icon = "👏"

        recent_activities.append({
            "icon": icon,
            "text": text,
            "time": format_time_ago(shoutout.created_at),
            "timestamp": shoutout.created_at,
            "type": "shoutout",
            "id": shoutout.id
        })

    # Reactions
    recent_reactions = Reaction.objects.filter(
        shoutout__sender=user,
        created_at__gte=week_ago
    ).order_by('-created_at')[:10]

    for r in recent_reactions:
        recent_activities.append({
            "icon": r.emoji,
            "text": f"{r.user.username} reacted {r.emoji} to your shoutout",
            "time": format_time_ago(r.created_at),
            "timestamp": r.created_at,
            "type": "reaction",
            "id": r.id
        })

    # Comments
    recent_comments = Comment.objects.filter(
        shoutout__sender=user,
        created_at__gte=week_ago,
        is_deleted=False
    ).order_by('-created_at')[:10]

    for c in recent_comments:
        recent_activities.append({
            "icon": "💬",
            "text": f"{c.user.username} commented on your shoutout",
            "time": format_time_ago(c.created_at),
            "timestamp": c.created_at,
            "type": "comment",
            "id": c.id
        })

    recent_activities.sort(key=lambda x: x["timestamp"], reverse=True)
    recent_activities = recent_activities[:10]

    # ===== 4. TOP RECIPIENTS =====
    top_recipients = User.objects.filter(
        shoutoutrecipient__shoutout__sender=user
    ).annotate(
        shoutout_count=Count('shoutoutrecipient'),
        last_shoutout_time=Max('shoutoutrecipient__shoutout__created_at')
    ).order_by('-shoutout_count')[:5]

    top_recipients_data = [
        {
            "rank": i,
            "id": r.id,
            "name": r.username,
            "email": r.email,
            "avatar": r.profile_image.url if r.profile_image else None,
            "count": r.shoutout_count,
            "department": r.department or "Not specified",
            "last_shoutout": format_time_ago(r.last_shoutout_time) if r.last_shoutout_time else "Never"
        }
        for i, r in enumerate(top_recipients, start=1)
    ]

    # ===== 5. WEEKLY ACTIVITY =====
    weekly_activity = []

    for i in range(6, -1, -1):
        date = timezone.now() - timedelta(days=i)
        start = date.replace(hour=0, minute=0, second=0, microsecond=0)
        end = date.replace(hour=23, minute=59, second=59, microsecond=999999)

        sent = ShoutOut.objects.filter(
        sender=user,
        created_at__range=(start, end)
    ).count()

    received = ShoutOutRecipient.objects.filter(
        recipient=user,
        shoutout__created_at__range=(start, end)
    ).count()

    weekly_activity.append({
        "date": date.strftime("%a"),           # Mon, Tue, Wed
        "full_date": date.strftime("%Y-%m-%d"),
        "shoutouts_sent": sent,
        "shoutouts_received": received,
        "total": sent + received
    })


    # ===== 6. TOP PERFORMERS =====
    top_performers = User.objects.filter(is_active=True).annotate(
    total_shoutouts_sent=Count('sent_shoutouts', distinct=True),
    total_shoutouts_received=Count('shoutoutrecipient', distinct=True),
    total_reactions=Count('sent_shoutouts__reactions', distinct=True),
    total_comments=Count('sent_shoutouts__comments', distinct=True),
    total_activity=ExpressionWrapper(
        Count('sent_shoutouts', distinct=True) +
        Count('shoutoutrecipient', distinct=True) +
        Count('sent_shoutouts__reactions', distinct=True) +
        Count('sent_shoutouts__comments', distinct=True),
        output_field=IntegerField()
    )
).order_by('-total_activity')[:5]

    top_performers_data = [
    {
        "rank": i,
        "id": u.id,
        "name": u.username,
        "avatar": u.profile_image.url if u.profile_image else None,
        "department": u.department or "Not specified",
        "shoutouts_sent": u.total_shoutouts_sent,
        "shoutouts_received": u.total_shoutouts_received,
        "reactions": u.total_reactions,
        "comments": u.total_comments,
        "total_score": u.total_activity,
        "is_current_user": (u.id == user.id),
    }
    for i, u in enumerate(top_performers, start=1)
     ]

    # ===== 7. DEPARTMENT STATS =====
    department_stats = User.objects.filter(
        department__isnull=False,
        is_active=True
    ).values("department").annotate(
        user_count=Count('id'),
        total_shoutouts_sent=Count('sent_shoutouts'),
        total_shoutouts_received=Count('shoutoutrecipient')
    ).order_by("-total_shoutouts_sent")[:5]

    # ===== 8. FEED =====
    
    # Filters
    sender = request.GET.get("sender")
    department = request.GET.get("department")

    if sender:
        shoutouts = shoutouts.filter(sender__id=sender)

    if department:
        shoutouts = shoutouts.filter(sender__department=department)

    # Reaction counts (CALCULATED IN PYTHON, NOT TEMPLATE)
    for s in shoutouts:
        s.likes = s.reactions.filter(emoji="👍").count()
        s.hearts = s.reactions.filter(emoji="❤️").count()
        s.party = s.reactions.filter(emoji="🎉").count()
        s.claps = s.reactions.filter(emoji="👏").count()

    # ===== 9. ACHIEVEMENTS =====
    achievements = []
    if total_shoutouts_sent >= 10:
        achievements.append({'icon': '🏆', 'title': 'ShoutOut Starter', 'description': 'Sent 10+ shoutouts', 'unlocked': True})
    if total_shoutouts_received >= 5:
        achievements.append({'icon': '⭐', 'title': 'Team Player', 'description': 'Received 5+ shoutouts', 'unlocked': True})
    if total_reactions >= 20:
        achievements.append({'icon': '🔥', 'title': 'Popular Poster', 'description': 'Got 20+ reactions', 'unlocked': True})
    if user_rank and user_rank <= 3:
        achievements.append({'icon': '👑', 'title': 'Top Performer', 'description': f'Ranked #{user_rank}', 'unlocked': True})

    # Locked achievements
    achievements.append({
        'icon': '🚀',
        'title': 'ShoutOut Champion',
        'description': 'Send 50+ shoutouts',
        'unlocked': total_shoutouts_sent >= 50,
        'progress': total_shoutouts_sent,
        'target': 50
    })

    achievements.append({
        'icon': '💖',
        'title': 'Comment Influencer',
        'description': 'Get 10+ comment likes',
        'unlocked': total_comment_likes >= 10,
        'progress': total_comment_likes,
        'target': 10
    })

    # ===== CONTEXT =====
    context = {
        "user": user,
        "user_department": user.department or "Not specified",
        "user_role": user.role,
        'notifications': user_notifications,
        'unread_count': unread_count,
        'page_title': 'Notifications',

        "total_shoutouts": total_shoutouts,
        "total_shoutouts_sent": total_shoutouts_sent,
        "total_shoutouts_received": total_shoutouts_received,
        "total_reactions": total_reactions,
        "total_comments": total_comments,
        "total_comment_likes": total_comment_likes,
        "user_rank": user_rank or "N/A",

        "recent_activities": recent_activities,
        "top_recipients": top_recipients_data,
        "weekly_activity": weekly_activity,
        "top_performers": top_performers_data,
        "department_stats": department_stats,
        "achievements": achievements,
        "shoutouts": shoutouts,
        "employees": User.objects.filter(role="employee"),
        "departments": User.objects.values_list("department", flat=True).distinct(),

        "current_date": timezone.now().strftime("%B %d, %Y"),
        "current_day": timezone.now().strftime("%A"),
    }

    return render(request, "shoutouts/dashboard.html", context)
def format_time_ago(timestamp):
    """Format timestamp to human-readable time ago"""
    if not timestamp:
        return "Unknown"
    
    now = timezone.now()
    diff = now - timestamp
    
    if diff < timedelta(minutes=1):
        return "just now"
    if diff < timedelta(hours=1):
        return f"{int(diff.total_seconds() / 60)}m ago"
    if diff < timedelta(days=1):
        return f"{int(diff.total_seconds() / 3600)}h ago"
    if diff < timedelta(days=7):
        return f"{diff.days}d ago"
    if diff < timedelta(days=30):
        return f"{diff.days // 7}w ago"
    if diff < timedelta(days=365):
        return f"{diff.days // 30}mo ago"
    return f"{diff.days // 365}y ago"
from datetime import timedelta
from django.db.models import Count

@login_required
def dashboard_analytics_api(request):
    """API endpoint for dashboard analytics (for AJAX updates)"""
    user = request.user
    
    # Calculate today's activity
    today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = timezone.now().replace(hour=23, minute=59, second=59, microsecond=999999)
    
    today_shoutouts_sent = ShoutOut.objects.filter(
        sender=user,
        created_at__range=(today_start, today_end)
    ).count()
    
    today_shoutouts_received = ShoutOutRecipient.objects.filter(
        recipient=user,
        shoutout__created_at__range=(today_start, today_end)
    ).count()
    
    today_reactions = Reaction.objects.filter(
        shoutout__sender=user,
        created_at__range=(today_start, today_end)
    ).count()
    
    today_comments = Comment.objects.filter(
        shoutout__sender=user,
        created_at__range=(today_start, today_end),
        is_deleted=False
    ).count()
    
    # Get recent notifications
    recent_notifications = []
    
    two_hours_ago = timezone.now() - timedelta(hours=2)

    # Comments
    new_comments = Comment.objects.filter(
        shoutout__sender=user,
        created_at__gte=two_hours_ago,
        is_deleted=False
    ).select_related('user', 'shoutout').order_by('-created_at')[:5]
    
    for comment in new_comments:
        recent_notifications.append({
            'type': 'comment',
            'message': f'{comment.user.username} commented on your shoutout',
            'time': comment.created_at.timestamp(),  # FIX: sorting numeric
            'time_text': format_time_ago(comment.created_at),
            'id': comment.id,
            'shoutout_id': comment.shoutout.id
        })

    # Reactions
    new_reactions = Reaction.objects.filter(
        shoutout__sender=user,
        created_at__gte=two_hours_ago
    ).select_related('user', 'shoutout').order_by('-created_at')[:5]
    
    for reaction in new_reactions:
        recent_notifications.append({
            'type': 'reaction',
            'message': f'{reaction.user.username} reacted {reaction.emoji} to your shoutout',
            'time': reaction.created_at.timestamp(),  # FIX
            'time_text': format_time_ago(reaction.created_at),
            'id': reaction.id,
            'shoutout_id': reaction.shoutout.id
        })
    
    # Sort by numeric timestamp
    recent_notifications.sort(key=lambda x: x['time'], reverse=True)
    
    return JsonResponse({
        'success': True,
        'today_stats': {
            'shoutouts_sent': today_shoutouts_sent,
            'shoutouts_received': today_shoutouts_received,
            'reactions': today_reactions,
            'comments': today_comments,
            'total_activity': today_shoutouts_sent + today_shoutouts_received + today_reactions + today_comments
        },
        'recent_notifications': recent_notifications,
        'server_time': timezone.now().strftime('%H:%M:%S'),
        'user_info': {
            'username': user.username,
            'email': user.email,
            'department': user.department or 'Not specified',
            'avatar_url': user.profile_image.url if user.profile_image else None
        }
    })
@login_required
def user_stats_api(request, user_id=None):
    """API endpoint for user statistics"""
    if user_id:
        target_user = User.objects.filter(id=user_id, is_active=True).first()
    else:
        target_user = request.user
    
    if not target_user:
        return JsonResponse({'error': 'User not found'}, status=404)
    
    shoutouts_sent = ShoutOut.objects.filter(sender=target_user).count()
    shoutouts_received = ShoutOutRecipient.objects.filter(recipient=target_user).count()
    
    reactions_data = Reaction.objects.filter(
        shoutout__sender=target_user
    ).values('emoji').annotate(count=Count('id')).order_by('-count')

    most_used_emoji = reactions_data.first() if reactions_data else None
    
    comments_made = Comment.objects.filter(user=target_user, is_deleted=False).count()
    comments_received = Comment.objects.filter(
        shoutout__sender=target_user, is_deleted=False
    ).count()
    
    streak = calculate_streak(target_user)
    
    return JsonResponse({
        'success': True,
        'user': {
            'id': target_user.id,
            'username': target_user.username,
            'email': target_user.email,
            'department': target_user.department or 'Not specified',
            'role': target_user.role,
            'joined_date': target_user.joined_at.strftime('%B %d, %Y') if target_user.joined_at else 'Unknown',
            'avatar_url': target_user.profile_image.url if target_user.profile_image else None
        },
        'statistics': {
            'shoutouts_sent': shoutouts_sent,
            'shoutouts_received': shoutouts_received,
            'total_shoutouts': shoutouts_sent + shoutouts_received,
            'reactions_received': sum(r['count'] for r in reactions_data),
            'reaction_breakdown': list(reactions_data),
            'most_used_emoji': most_used_emoji,
            'comments_made': comments_made,
            'comments_received': comments_received,
            'streak_days': streak,
            'average_shoutouts_per_day': round(
                shoutouts_sent / max(1, (timezone.now() - target_user.joined_at).days), 2
            ) if target_user.joined_at else 0
        }
    })
@login_required
def leaderboard_api(request):
    """API endpoint for leaderboard data"""
    time_filter = request.GET.get('time', 'all')
    
    now = timezone.now()
    if time_filter == 'week':
        start_date = now - timedelta(days=7)
    elif time_filter == 'month':
        start_date = now - timedelta(days=30)
    else:
        start_date = None
    
    shoutout_filter = Q()
    reaction_filter = Q()
    comment_filter = Q()
    
    if start_date:
        shoutout_filter &= Q(created_at__gte=start_date)
        reaction_filter &= Q(created_at__gte=start_date)
        comment_filter &= Q(created_at__gte=start_date)
    
    leaderboard_data = User.objects.filter(is_active=True).annotate(
        shoutouts_sent=Count('sent_shoutouts', filter=shoutout_filter),
        shoutouts_received=Count('shoutoutrecipient', filter=shoutout_filter),   # FIXED
        reactions_given=Count('reaction', filter=reaction_filter),
        reactions_received=Count('sent_shoutouts__reactions', filter=reaction_filter),
        comments_made=Count('comment', filter=comment_filter),
        comments_received=Count('sent_shoutouts__comments', filter=comment_filter),
        
        total_score=(
            Count('sent_shoutouts', filter=shoutout_filter) * 10 +
            Count('shoutoutrecipient', filter=shoutout_filter) * 5 +       # FIXED
            Count('reaction', filter=reaction_filter) * 2 +
            Count('sent_shoutouts__reactions', filter=reaction_filter) * 3 +
            Count('comment', filter=comment_filter) * 3 +
            Count('sent_shoutouts__comments', filter=comment_filter) * 2
        )
    ).order_by('-total_score')[:20]
    
    leaderboard = []
    for rank, user in enumerate(leaderboard_data, start=1):
        leaderboard.append({
            'rank': rank,
            'user_id': user.id,
            'username': user.username,
            'department': user.department or 'Not specified',
            'avatar_url': user.profile_image.url if user.profile_image else None,
            'shoutouts_sent': user.shoutouts_sent,
            'shoutouts_received': user.shoutouts_received,
            'reactions_given': user.reactions_given,
            'reactions_received': user.reactions_received,
            'comments_made': user.comments_made,
            'comments_received': user.comments_received,
            'total_score': user.total_score,
            'is_current_user': (user.id == request.user.id)
        })
    
    return JsonResponse({
        'success': True,
        'time_filter': time_filter,
        'leaderboard': leaderboard,
        'last_updated': now.strftime('%Y-%m-%d %H:%M:%S')
    })
#delete and edit shoutouts 
# views.py
from django.http import JsonResponse,HttpResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.shortcuts import get_object_or_404
from .models import ShoutOut

@login_required
@require_POST
def edit_shoutout_ajax(request, shoutout_id):
    shoutout = get_object_or_404(ShoutOut, id=shoutout_id)
    
    # Check permission
    if shoutout.sender != request.user:
        return JsonResponse({'ok': False, 'error': 'You can only edit your own shoutouts'})
    
    message = request.POST.get('message', '').strip()
    if not message:
        return JsonResponse({'ok': False, 'error': 'Message cannot be empty'})
    
    shoutout.message = message
    shoutout.save()
    
    return JsonResponse({'ok': True})

@login_required
@require_POST
def delete_shoutout_ajax(request, shoutout_id):
    shoutout = get_object_or_404(ShoutOut, id=shoutout_id)
    
    # Check permission
    if shoutout.sender != request.user:
        return JsonResponse({'ok': False, 'error': 'You can only delete your own shoutouts'})
    
    shoutout.delete()
    
    return JsonResponse({'ok': True})
# Add this temporary view to test
@login_required
def test_edit(request, shoutout_id):
    return HttpResponse(f"Test successful! Shoutout ID: {shoutout_id}")
# views.py
from django.http import JsonResponse
from django.views.decorators.http import require_GET

@require_GET
@login_required
def get_reaction_counts(request, shoutout_id):
    shoutout = get_object_or_404(ShoutOut, id=shoutout_id)
    
    # Get all reaction counts
    counts = {
        '👍': shoutout.reactions.filter(emoji="👍").count(),
        '❤️': shoutout.reactions.filter(emoji="❤️").count(),
        '🎉': shoutout.reactions.filter(emoji="🎉").count(),
        '👏': shoutout.reactions.filter(emoji="👏").count(),
    }
    
    return JsonResponse({'ok': True, 'counts': counts})
# views.py
from django.http import JsonResponse
from django.views.decorators.http import require_POST

@login_required
@require_POST
def delete_shoutout_ajax(request, shoutout_id):
    shoutout = get_object_or_404(ShoutOut, id=shoutout_id)
    
    # Check permission
    if shoutout.sender != request.user:
        return JsonResponse({'ok': False, 'error': 'You can only delete your own shoutouts'})
    
    # Delete the shoutout
    shoutout.delete()
    
    return JsonResponse({'ok': True})
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count, Q, Subquery, OuterRef
from .models import User, ShoutOut, ShoutOutRecipient, Reaction, Comment, CommentLike
from django.utils import timezone
from datetime import timedelta
import json

@login_required
def profile_page(request):
    """Profile page view"""
    user = request.user
    
    # Get user's shout-out statistics - USING YOUR MODELS
    sent_count = ShoutOut.objects.filter(sender=user).count()
    
    # For received count, use ShoutOutRecipient model
    received_count = ShoutOutRecipient.objects.filter(recipient=user).count()
    
    # Get reactions where user is recipient of shoutout
    # First get all shoutouts where user is a recipient
    user_shoutouts = ShoutOut.objects.filter(
        Q(sender=user) | Q(recipients__recipient=user)
    ).distinct()
    reaction_count = Reaction.objects.filter(shoutout__in=user_shoutouts).count()
    
    # Get comments where user is recipient of shoutout
    comment_count = Comment.objects.filter(shoutout__in=user_shoutouts).count()
    
    # Get user's recent shout-outs
    recent_shoutouts = ShoutOut.objects.filter(
        Q(sender=user) | Q(recipients__recipient=user)
    ).distinct().order_by('-created_at')[:5]
    
    # Get user's most recent reactions given
    recent_reactions = Reaction.objects.filter(user=user).select_related('shoutout')[:5]
    
    # Calculate appreciation score
    appreciation_score = (received_count * 10) + (reaction_count * 5) + (comment_count * 3)
    
    # Get achievements
    achievements = []
    if sent_count >= 10:
        achievements.append({"title": "Motivator", "icon": "📢", "description": "Sent 10+ shout-outs"})
    if received_count >= 5:
        achievements.append({"title": "Team Star", "icon": "⭐", "description": "Received 5+ shout-outs"})
    if appreciation_score >= 100:
        achievements.append({"title": "Appreciation Pro", "icon": "🏆", "description": "High appreciation score"})
    
    # Get user rank - simple implementation
    all_users = User.objects.all()
    user_rank = None
    user_scores = []
    
    for u in all_users:
        # Calculate score for each user
        u_sent = ShoutOut.objects.filter(sender=u).count()
        u_received = ShoutOutRecipient.objects.filter(recipient=u).count()
        u_shoutouts = ShoutOut.objects.filter(
            Q(sender=u) | Q(recipients__recipient=u)
        ).distinct()
        u_reactions = Reaction.objects.filter(shoutout__in=u_shoutouts).count()
        u_comments = Comment.objects.filter(shoutout__in=u_shoutouts).count()
        u_score = (u_received * 10) + (u_reactions * 5) + (u_comments * 3)
        user_scores.append((u.id, u_score))
    
    # Sort by score descending
    user_scores.sort(key=lambda x: x[1], reverse=True)
    
    # Find user's rank
    for rank, (user_id, score) in enumerate(user_scores, start=1):
        if user_id == user.id:
            user_rank = rank
            break
    
    # Get skills list if available
    skills_list = []
    if hasattr(user, 'skills') and user.skills:
        skills_list = [skill.strip() for skill in user.skills.split(',')]
    
    context = {
        'user': user,
        'sent_count': sent_count,
        'received_count': received_count,
        'reaction_count': reaction_count,
        'comment_count': comment_count,
        'appreciation_score': appreciation_score,
        'recent_shoutouts': recent_shoutouts,
        'recent_reactions': recent_reactions,
        'achievements': achievements,
        'skills_list': skills_list,
        'user_rank': user_rank,
    }
    
    return render(request, 'shoutouts/profile_page.html', context)

@login_required
def edit_profile(request):
    """Edit profile view"""
    user = request.user
    
    if request.method == 'POST':
        # Handle form submission
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        phone = request.POST.get('phone', '').strip()
        bio = request.POST.get('bio', '').strip()
        job_title = request.POST.get('job_title', '').strip()
        location = request.POST.get('location', '').strip()
        skills = request.POST.get('skills', '').strip()
        
        # Update user fields
        user.first_name = first_name
        user.last_name = last_name
        user.phone = phone
        user.bio = bio
        user.job_title = job_title
        user.location = location
        user.skills = skills
        
        # Handle profile image upload
        if 'profile_image' in request.FILES:
            user.profile_image = request.FILES['profile_image']
        
        user.save()
        messages.success(request, 'Profile updated successfully!')
        return redirect('profile_page')
    
    # Get current skills as string
    skills_str = ''
    if hasattr(user, 'skills'):
        skills_str = user.skills or ''
    
    context = {
        'user': user,
        'skills_str': skills_str
    }
    
    return render(request, 'shoutouts/edit_profile.html', context)

@login_required
def user_activity(request):
    """User activity timeline"""
    user = request.user
    
    # Get all activities
    activities = []
    
    # Add shout-outs sent
    sent_shoutouts = ShoutOut.objects.filter(sender=user).order_by('-created_at')[:10]
    for shoutout in sent_shoutouts:
        # Get recipients
        recipients = shoutout.recipients.all()[:2]
        names = []
        for recipient in recipients:
            name = recipient.recipient.get_full_name() or recipient.recipient.email
            names.append(name)
        
        activities.append({
            'type': 'shoutout_sent',
            'user': user,
            'shoutout': shoutout,
            'timestamp': shoutout.created_at,
            'message': f"You shouted to {', '.join(names)}"
        })
    
    # Add shout-outs received
    received_shoutouts = ShoutOut.objects.filter(recipients__recipient=user).distinct().order_by('-created_at')[:10]
    for shoutout in received_shoutouts:
        sender_name = shoutout.sender.get_full_name() or shoutout.sender.email
        activities.append({
            'type': 'shoutout_received',
            'user': shoutout.sender,
            'shoutout': shoutout,
            'timestamp': shoutout.created_at,
            'message': f"{sender_name} shouted to you"
        })
    
    # Add reactions given
    reactions_given = Reaction.objects.filter(user=user).select_related('shoutout').order_by('-created_at')[:10]
    for reaction in reactions_given:
        activities.append({
            'type': 'reaction_given',
            'user': user,
            'shoutout': reaction.shoutout,
            'timestamp': reaction.created_at,
            'message': f"You {reaction.emoji}d a shout-out"
        })
    
    # Add comments made
    comments_made = Comment.objects.filter(user=user).select_related('shoutout').order_by('-created_at')[:10]
    for comment in comments_made:
        activities.append({
            'type': 'comment_made',
            'user': user,
            'shoutout': comment.shoutout,
            'timestamp': comment.created_at,
            'message': f"You commented on a shout-out"
        })
    
    # Sort activities by timestamp
    activities.sort(key=lambda x: x['timestamp'], reverse=True)
    
    context = {
        'activities': activities[:20],
        'profile_user': user,
    }
    
    return render(request, 'shoutouts/user_activity.html', context)

# Add these helper functions for API endpoints if needed
@login_required
def update_profile_picture(request):
    """API endpoint to update profile picture"""
    if request.method == 'POST' and request.FILES.get('profile_image'):
        user = request.user
        user.profile_image = request.FILES['profile_image']
        user.save()
        
        return JsonResponse({
            'success': True,
            'image_url': user.profile_image.url if user.profile_image else ''
        })
    
    return JsonResponse({'error': 'No image provided'}, status=400)
#profile of users 
# views.py - UNIVERSAL SOLUTION
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from .models import ShoutOut, ShoutOutRecipient
from django.db.models import Count, Q

@login_required
def user_profile(request, user_id):
    user = get_object_or_404(User, id=user_id)
    
    # ALWAYS works for sent
    sent_shoutouts = ShoutOut.objects.filter(sender=user).count()
    recent_shoutouts_sent = ShoutOut.objects.filter(sender=user).order_by('-created_at')[:]
    
    # For received shoutouts - CORRECTED VERSION
    received_shoutouts = 0
    recent_shoutouts_received = []
    
    try:
        print(f"DEBUG: Trying to get received shoutouts for user {user.username}")
        
        # METHOD 1: Try through ShoutOutRecipient model
        # First, let's check if ShoutOutRecipient model exists
        try:
            # Get the recipient relationships
            recipient_entries = ShoutOutRecipient.objects.filter(recipient=user).select_related('shoutout')
            print(f"DEBUG: Found {recipient_entries.count()} recipient entries")
            
            # Extract shoutouts from the relationships
            recent_shoutouts_received = []
            for entry in recipient_entries:
                if entry.shoutout:
                    recent_shoutouts_received.append(entry.shoutout)
            
            # Remove duplicates and sort by created_at
            recent_shoutouts_received = list({s.id: s for s in recent_shoutouts_received}.values())
            recent_shoutouts_received.sort(key=lambda x: x.created_at, reverse=True)
            recent_shoutouts_received = recent_shoutouts_received[:5]
            
            received_shoutouts = len(recent_shoutouts_received)
            
            print(f"DEBUG: Method 1 successful - Found {received_shoutouts} shoutouts")
            
        except Exception as e:
            print(f"DEBUG: Method 1 failed: {e}")
            
            # METHOD 2: Try direct ManyToMany
            try:
                received_shoutouts = ShoutOut.objects.filter(recipients=user).count()
                recent_shoutouts_received = ShoutOut.objects.filter(
                    recipients=user
                ).order_by('-created_at').distinct()[:]
                
                print(f"DEBUG: Method 2 successful - Found {received_shoutouts} shoutouts")
                
            except Exception as e2:
                print(f"DEBUG: Method 2 failed: {e2}")
                
                # METHOD 3: Try __in lookup
                try:
                    received_shoutouts = ShoutOut.objects.filter(recipients__in=[user]).count()
                    recent_shoutouts_received = ShoutOut.objects.filter(
                        recipients__in=[user]
                    ).order_by('-created_at').distinct()[:5]
                    
                    print(f"DEBUG: Method 3 successful - Found {received_shoutouts} shoutouts")
                    
                except Exception as e3:
                    print(f"DEBUG: Method 3 failed: {e3}")
                    
                    # METHOD 4: Try reverse relationship
                    try:
                        if hasattr(user, 'shoutout_recipient_set'):
                            recipient_entries = user.shoutout_recipient_set.all().select_related('shoutout')
                            recent_shoutouts_received = [entry.shoutout for entry in recipient_entries if entry.shoutout]
                            recent_shoutouts_received = list(set(recent_shoutouts_received))
                            recent_shoutouts_received.sort(key=lambda x: x.created_at, reverse=True)
                            recent_shoutouts_received = recent_shoutouts_received[:5]
                            received_shoutouts = len(recent_shoutouts_received)
                            
                            print(f"DEBUG: Method 4 successful - Found {received_shoutouts} shoutouts")
                        else:
                            print("DEBUG: Method 4 - No shoutout_recipient_set found")
                            recent_shoutouts_received = []
                            received_shoutouts = 0
                            
                    except Exception as e4:
                        print(f"DEBUG: Method 4 failed: {e4}")
                        recent_shoutouts_received = []
                        received_shoutouts = 0
    
    except Exception as general_error:
        print(f"DEBUG: General error in received shoutouts: {general_error}")
        recent_shoutouts_received = []
        received_shoutouts = 0
    
    # Print debug info
    print(f"DEBUG: User: {user.username}")
    print(f"DEBUG: Sent shoutouts: {sent_shoutouts}")
    print(f"DEBUG: Received shoutouts: {received_shoutouts}")
    print(f"DEBUG: Recent sent count: {len(recent_shoutouts_sent)}")
    print(f"DEBUG: Recent received count: {len(recent_shoutouts_received)}")
    
    # Print details of received shoutouts
    for i, shoutout in enumerate(recent_shoutouts_received):
        print(f"DEBUG: Received shoutout {i+1}: ID={shoutout.id}, Sender={shoutout.sender.username if shoutout.sender else 'None'}, Message={shoutout.message[:50]}...")
    for s in recent_shoutouts_sent:
        s.likes = s.reactions.filter(emoji="👍").count()
        s.hearts = s.reactions.filter(emoji="❤️").count()
        s.party = s.reactions.filter(emoji="🎉").count()
        s.claps = s.reactions.filter(emoji="👏").count()
    for s in recent_shoutouts_received:
        s.likes = s.reactions.filter(emoji="👍").count()
        s.hearts = s.reactions.filter(emoji="❤️").count()
        s.party = s.reactions.filter(emoji="🎉").count()
        s.claps = s.reactions.filter(emoji="👏").count()        

    
    context = {
        'profile_user': user,
        'sent_shoutouts': sent_shoutouts,
        'received_shoutouts': received_shoutouts,
        'recent_shoutouts_sent': recent_shoutouts_sent,
        'recent_shoutouts_received': recent_shoutouts_received,
    }
    
    return render(request, 'shoutouts/user_profile.html', context)  
#model
# views.py
@login_required
def user_profile_modal(request, user_id):
    user = get_object_or_404(User, id=user_id)
    
    context = {
        'profile_user': user,
        'is_modal': True,  # Flag to use simplified template
    }
    
    return render(request, 'shoutouts/user_profile.html', context)
#instagram 
# views.py
@login_required
def shoutout_detail_api(request, shoutout_id):
    shoutout = get_object_or_404(ShoutOut, id=shoutout_id)
    
    data = {
        'ok': True,
        'id': shoutout.id,
        'message': shoutout.message,
        'image_url': shoutout.image.url if shoutout.image else None,
        'sender_id': shoutout.sender.id,
        'sender_username': shoutout.sender.username,
        'sender_avatar': shoutout.sender.profile_image.url if hasattr(shoutout.sender, 'profile_image') and shoutout.sender.profile_image else None,
        'created_at': shoutout.created_at.isoformat(),
        'likes': shoutout.likes,
        'hearts': shoutout.hearts,
        'claps': shoutout.claps,
        'comments_count': shoutout.comments.count(),
        'recipients': [
            {
                'id': recipient.id,
                'username': recipient.username,
                'avatar': recipient.profile_image.url if hasattr(recipient, 'profile_image') and recipient.profile_image else None
            }
            for recipient in shoutout.recipients.all()
        ]
    }
    
    return JsonResponse(data)

# urls.py
#instagram type profile picture vieww 
# views.py - Add these functions
from django.http import JsonResponse
from django.shortcuts import get_object_or_404

from .models import User, ShoutOut, ShoutOutRecipient, Reaction, Comment, CommentLike,User

from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.contrib.auth.decorators import login_required

from .models import ShoutOut, ShoutOutRecipient, Reaction, Comment, CommentLike,User
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.contrib.auth.decorators import login_required

from .models import ShoutOut, ShoutOutRecipient, Reaction, Comment, CommentLike

from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.contrib.auth.decorators import login_required

from .models import ShoutOut, Reaction, Comment

from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.contrib.auth.decorators import login_required
from .models import ShoutOut, ShoutOutRecipient, Reaction, Comment
 #Instagram API views (CORRECTED for your model structure)
@login_required
def instagram_profile_api(request, user_id): 
    """API endpoint for Instagram-style profile"""
    user = get_object_or_404(User, id=user_id)
    
    # Get user stats
    posts_count = ShoutOut.objects.filter(sender=user).count()
    
    # Get received count using your model structure
    try:
        received_count = ShoutOut.objects.filter(shoutoutrecipient__recipient=user).count()
    except:
        received_count = 0
    
    data = {
        'ok': True,
        'user_id': user.id,
        'username': user.username,
        'full_name': user.get_full_name() or user.username,
        'avatar_url': user.profile_image.url if hasattr(user, 'profile_image') and user.profile_image else None,
        'bio': getattr(user.profile, 'bio', None) if hasattr(user, 'profile') else None,
        'website': getattr(user.profile, 'website', None) if hasattr(user, 'profile') else None,
        'posts_count': posts_count,
        'received_count': received_count,
        'following_count': 0,
        'followers_count': 0,
    }
    
    return JsonResponse(data)

@login_required
def user_posts_api(request, user_id):
    """API endpoint for user's posts"""
    user = get_object_or_404(User, id=user_id)
    posts = ShoutOut.objects.filter(sender=user).order_by('-created_at')[:12]
    
    posts_data = []
    for post in posts:
        # Count hearts reactions safely
        hearts_count = 0
        try:
            hearts_count = Reaction.objects.filter(shoutout=post, emoji='❤️').count()
        except:
            pass
        
        posts_data.append({
            'id': post.id,
            'message_preview': post.message[:100] + ('...' if len(post.message) > 100 else ''),
            'image_url': post.image.url if post.image else None,
            'hearts_count': hearts_count,
            'comments_count': post.comments.count(),
            'created_at': post.created_at.isoformat(),
        })
    
    return JsonResponse({'ok': True, 'posts': posts_data})

@login_required
def user_received_api(request, user_id):
    """API endpoint for shoutouts received by user"""
    user = get_object_or_404(User, id=user_id)
    
    received_data = []
    try:
        # Use your model structure
        received_shoutouts = ShoutOut.objects.filter(
            shoutoutrecipient__recipient=user
        ).order_by('-created_at')[:12]
        
        for shoutout in received_shoutouts:
            hearts_count = 0
            try:
                hearts_count = Reaction.objects.filter(shoutout=shoutout, emoji='❤️').count()
            except:
                pass
            
            received_data.append({
                'id': shoutout.id,
                'message_preview': shoutout.message[:100] + ('...' if len(shoutout.message) > 100 else ''),
                'image_url': shoutout.image.url if shoutout.image else None,
                'sender_name': shoutout.sender.username,
                'hearts_count': hearts_count,
                'comments_count': shoutout.comments.count(),
                'created_at': shoutout.created_at.isoformat(),
            })
    except Exception as e:
        print(f"Error in user_received_api: {e}")
    
    return JsonResponse({'ok': True, 'received': received_data})

@login_required
def all_user_posts_api(request, user_id):
    """API endpoint for ALL user posts (for infinite scroll)"""
    user = get_object_or_404(User, id=user_id)
    offset = int(request.GET.get('offset', 0))
    limit = int(request.GET.get('limit', 12))
    
    posts = ShoutOut.objects.filter(sender=user).order_by('-created_at')[offset:offset+limit]
    
    posts_data = []
    for post in posts:
        hearts_count = 0
        try:
            hearts_count = Reaction.objects.filter(shoutout=post, emoji='❤️').count()
        except:
            pass
        
        posts_data.append({
            'id': post.id,
            'message_preview': post.message[:100] + ('...' if len(post.message) > 100 else ''),
            'image_url': post.image.url if post.image else None,
            'hearts_count': hearts_count,
            'comments_count': post.comments.count(),
            'created_at': post.created_at.isoformat(),
        })
    
    has_more = ShoutOut.objects.filter(sender=user).count() > offset + limit
    
    return JsonResponse({'ok': True, 'posts': posts_data, 'has_more': has_more})

@login_required
def all_user_received_api(request, user_id):
    """API endpoint for ALL received shoutouts (for infinite scroll)"""
    user = get_object_or_404(User, id=user_id)
    offset = int(request.GET.get('offset', 0))
    limit = int(request.GET.get('limit', 12))
    
    received_data = []
    try:
        # Use your model structure
        received_shoutouts = ShoutOut.objects.filter(
            shoutoutrecipient__recipient=user
        ).order_by('-created_at').distinct()[offset:offset+limit]
        
        for shoutout in received_shoutouts:
            hearts_count = 0
            try:
                hearts_count = Reaction.objects.filter(shoutout=shoutout, emoji='❤️').count()
            except:
                pass
            
            received_data.append({
                'id': shoutout.id,
                'message_preview': shoutout.message[:100] + ('...' if len(shoutout.message) > 100 else ''),
                'image_url': shoutout.image.url if shoutout.image else None,
                'sender_name': shoutout.sender.username,
                'hearts_count': hearts_count,
                'comments_count': shoutout.comments.count(),
                'created_at': shoutout.created_at.isoformat(),
            })
    except Exception as e:
        print(f"Error in all_user_received_api: {e}")
        received_shoutouts = []
    
    total_count = 0
    try:
        total_count = ShoutOut.objects.filter(shoutoutrecipient__recipient=user).count()
    except:
        pass
    
    has_more = total_count > offset + limit
    
    return JsonResponse({'ok': True, 'received': received_data, 'has_more': has_more})

# FIXED shoutout detail API for your model structure
@login_required
def shoutout_detail_api(request, shoutout_id):
    """API endpoint for shoutout details"""
    shoutout = get_object_or_404(ShoutOut, id=shoutout_id)
    
    # Count reactions safely
    hearts_count = 0
    claps_count = 0
    party_count = 0
    
    try:
        hearts_count = Reaction.objects.filter(shoutout=shoutout, emoji='❤️').count()
        claps_count = Reaction.objects.filter(shoutout=shoutout, emoji='👏').count()
        party_count = Reaction.objects.filter(shoutout=shoutout, emoji='🎉').count()
    except:
        pass
    
    # Get recipients based on your model
    recipients = []
    try:
        # Try through ShoutOutRecipient model
        recipient_objs = ShoutOutRecipient.objects.filter(shoutout=shoutout).select_related('recipient')
        for recipient_obj in recipient_objs:
            user_obj = recipient_obj.recipient  # Using 'recipient' field based on your code
            recipients.append({
                'id': user_obj.id,
                'username': user_obj.username,
                'avatar_url': user_obj.profile_image.url if hasattr(user_obj, 'profile_image') and user_obj.profile_image else None,
            })
    except Exception as e:
        print(f"Error getting recipients: {e}")
        # Fallback
        try:
            for user_obj in shoutout.recipients.all():
                recipients.append({
                    'id': user_obj.id,
                    'username': user_obj.username,
                })
        except:
            pass
    
    data = {
        'ok': True,
        'id': shoutout.id,
        'message': shoutout.message,
        'image_url': shoutout.image.url if shoutout.image else None,
        'hearts': hearts_count,
        'claps': claps_count,
        'party': party_count,
        'comments_count': shoutout.comments.count(),
        'created_at': shoutout.created_at.isoformat(),
        'sender_username': shoutout.sender.username,
        'sender_avatar': shoutout.sender.profile_image.url if hasattr(shoutout.sender, 'profile_image') and shoutout.sender.profile_image else None,
        'recipients': recipients,
    }
    
    return JsonResponse(data)
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from .models import ShoutOut, Reaction,User

from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from .models import ShoutOut, Reaction
# views.py
@login_required
def myshoutouts(request):
    """View for user to see only their own shoutouts"""
    # Get only shoutouts sent by the current user
    user_shoutouts = ShoutOut.objects.filter(
        sender=request.user
    ).order_by('-created_at')
    
    # Get count for stats
    shoutouts_count = user_shoutouts.count()
    
    # Prepare shoutouts data with recipients
    shoutouts_with_data = []
    for shoutout in user_shoutouts:
        # Get recipients through ShoutOutRecipient model
        recipients = []
        try:
            # Get recipient items and extract the User objects
            recipient_items = ShoutOutRecipient.objects.filter(
                shoutout=shoutout
            ).select_related('recipient')
            
            for item in recipient_items:
                if hasattr(item, 'recipient') and item.recipient:
                    recipients.append(item.recipient)
        except Exception as e:
            print(f"Error getting recipients for shoutout {shoutout.id}: {e}")
        
        # Count reactions
        hearts_count = Reaction.objects.filter(shoutout=shoutout, emoji='❤️').count()
        claps_count = Reaction.objects.filter(shoutout=shoutout, emoji='👏').count()
        party_count = Reaction.objects.filter(shoutout=shoutout, emoji='🎉').count()
        
        shoutouts_with_data.append({
            'shoutout': shoutout,
            'recipients': recipients,  # This is now a list of User objects
            'hearts_count': hearts_count,
            'claps_count': claps_count,
            'party_count': party_count,
            'comments_count': shoutout.comments.count(),
        })
    
    context = {
        'shoutouts': shoutouts_with_data,
        'shoutouts_count': shoutouts_count,
        'page_title': 'My Shoutouts',
    }
    
    return render(request, 'shoutouts/myshoutouts.html', context)
#ntification
# views.py - Notification and Message Views
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.db.models import Q
from .models import Notification, PrivateMessage, Reaction, ShoutOut, Comment
import json

# ========== NOTIFICATION VIEWS ==========

@login_required
def notifications(request):
    """View all notifications"""
    user_notifications = Notification.objects.filter(user=request.user).order_by('-created_at')
    unread_count = user_notifications.filter(is_read=False).count()
    
    
    context = {
        'notifications': user_notifications,
        'unread_count': unread_count,
        'page_title': 'Notifications',
    }
    print(f"\n{'='*60}")
    print(f"DEBUG: notifications view called")
    print(f"User: {request.user.username} (ID: {request.user.id})")
    print(f"Request method: {request.method}")
    print(f"Session key: {request.session.session_key}")
    print(f"{'='*60}")
    
    # Get notifications with debug
    try:
        user_notifications = Notification.objects.filter(user=request.user).order_by('-created_at')
        print(f"Total notifications in DB: {user_notifications.count()}")
        
        for i, notif in enumerate(user_notifications[:5]):
            print(f"  {i+1}. ID: {notif.id}")
            print(f"     Type: {notif.notification_type}")
            print(f"     Message: {notif.message}")
            print(f"     Created: {notif.created_at}")
            print(f"     Is Read: {notif.is_read}")
        
        unread_count = user_notifications.filter(is_read=False).count()
        print(f"\nUnread notifications: {unread_count}")
        
    except Exception as e:
        print(f"ERROR getting notifications: {e}")
        user_notifications = []
        unread_count = 0
    
    context = {
        'notifications': user_notifications,
        'unread_count': unread_count,
        'page_title': 'Notifications',
    }
    
    print(f"\nPassing to template: {len(user_notifications)} notifications")
    print(f"{'='*60}\n")
    
    return render(request, 'shoutouts/notifications.html', context)

@login_required
def mark_notification_read(request, notification_id):
    """Mark a notification as read (AJAX)"""
    try:
        notification = Notification.objects.get(id=notification_id, user=request.user)
        notification.is_read = True
        notification.save()
        return JsonResponse({'success': True})
    except Notification.DoesNotExist:
        return JsonResponse({'success': False}, status=404)

@login_required
def mark_all_notifications_read(request):
    """Mark all notifications as read (AJAX)"""
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return JsonResponse({'success': True})

@login_required
def get_unread_count(request):
    """Get unread notifications count (AJAX)"""
    count = Notification.objects.filter(user=request.user, is_read=False).count()
    return JsonResponse({'count': count})

# ========== MESSAGE VIEWS ==========
''''
@login_required
def messages(request):
    """View messages inbox"""
    # Get all conversations
    sent_messages = PrivateMessage.objects.filter(sender=request.user)
    received_messages = PrivateMessage.objects.filter(recipient=request.user)
    
    # Get unique users you've messaged or who messaged you
    conversation_users = set()
    
    for msg in sent_messages:
        conversation_users.add(msg.recipient)
    
    for msg in received_messages:
        conversation_users.add(msg.sender)
    
    # Get last message with each user
    conversations = []
    for user in conversation_users:
        last_message = PrivateMessage.objects.filter(
            Q(sender=request.user, recipient=user) | Q(sender=user, recipient=request.user)
        ).order_by('-created_at').first()
        
        unread_count = PrivateMessage.objects.filter(
            sender=user, recipient=request.user, is_read=False
        ).count()
        
        conversations.append({
            'user': user,
            'last_message': last_message,
            'unread_count': unread_count,
        })
    
    # Sort by last message time
    conversations.sort(key=lambda x: x['last_message'].created_at if x['last_message'] else timezone.now(), reverse=True)
    
    context = {
        'conversations': conversations,
        'unread_messages': PrivateMessage.objects.filter(recipient=request.user, is_read=False).count(),
        'page_title': 'Messages',
    }
    
    return render(request, 'shoutouts/messages.html', context)

@login_required
def conversation(request, user_id):
    """View conversation with a specific user"""
    other_user = get_object_or_404(User, id=user_id)
    
    # Mark messages as read
    PrivateMessage.objects.filter(sender=other_user, recipient=request.user, is_read=False).update(is_read=True)
    
    # Get messages between users
    messages = PrivateMessage.objects.filter(
        Q(sender=request.user, recipient=other_user) | Q(sender=other_user, recipient=request.user)
    ).order_by('created_at')
    
    if request.method == 'POST':
        message_text = request.POST.get('message', '').strip()
        if message_text:
            PrivateMessage.objects.create(
                sender=request.user,
                recipient=other_user,
                message=message_text
            )
            
            # Create notification for recipient
            Notification.objects.create(
                user=other_user,
                sender=request.user,
                notification_type='message',
                message=f"{request.user.username} sent you a message"
            )
            
            return redirect('conversation', user_id=user_id)
    
    context = {
        'other_user': other_user,
        'messages': messages,
        'page_title': f"Chat with {other_user.username}",
    }
    
    return render(request, 'shoutouts/conversation.html', context)

@login_required
def send_message(request, user_id):
    """Send a message (AJAX)"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            message_text = data.get('message', '').strip()
            recipient = get_object_or_404(User, id=user_id)
            
            if message_text:
                message = PrivateMessage.objects.create(
                    sender=request.user,
                    recipient=recipient,
                    message=message_text
                )
                
                # Create notification
                Notification.objects.create(
                    user=recipient,
                    sender=request.user,
                    notification_type='message',
                    message=f"{request.user.username} sent you a message"
                )
                
                return JsonResponse({
                    'success': True,
                    'message_id': str(message.id),
                    'created_at': message.created_at.isoformat(),
                    'time_ago': message.time_ago,
                })
            
            return JsonResponse({'success': False, 'error': 'Message is empty'})
        except json.JSONDecodeError:
            return JsonResponse({'success': False, 'error': 'Invalid JSON'})
    
    return JsonResponse({'success': False, 'error': 'Invalid request method'})
'''
# ========== NOTIFICATION CREATION FUNCTIONS ==========

def create_reaction_notification(reaction):
    """Create notification when someone reacts to a shoutout"""
    if reaction.shoutout.sender != reaction.user:  # Don't notify if user reacts to own shoutout
        Notification.objects.create(
            user=reaction.shoutout.sender,
            sender=reaction.user,
            notification_type='reaction',
            message=f"{reaction.user.username} reacted with {reaction.emoji} to your shoutout",
            shoutout=reaction.shoutout
        )

def create_shoutout_notification(shoutout, recipient):
    """Create notification when someone sends a shoutout"""
    if shoutout.sender != recipient:  # Don't notify if user sends shoutout to self
        Notification.objects.create(
            user=recipient,
            sender=shoutout.sender,
            notification_type='shoutout',
            message=f"{shoutout.sender.username} sent you a shoutout",
            shoutout=shoutout
        )

def create_comment_notification(comment):
    """Create notification when someone comments on a shoutout"""
    if comment.shoutout.sender != comment.user:  # Don't notify if user comments on own shoutout
        Notification.objects.create(
            user=comment.shoutout.sender,
            sender=comment.user,
            notification_type='comment',
            message=f"{comment.user.username} commented on your shoutout",
            shoutout=comment.shoutout
        )

def create_follow_notification(follower, followed):
    """Create notification when someone follows you"""
    if follower != followed:  # Don't notify if user follows self
        Notification.objects.create(
            user=followed,
            sender=follower,
            notification_type='follow',
            message=f"{follower.username} started following you"
        )

#details
def shoutout_detail_page(request, shoutout_id):
    """Render the shoutout detail page"""
    context = {
        'shoutout_id': shoutout_id,
    }
    return render(request, 'shoutouts/detail.html', context)   
# views.py - Enhanced messaging views
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.db.models import Q, Count, Max, Case, When, IntegerField
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
import json
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
import time
from .models import User,PrivateMessage, MessageLike, Notification
import uuid

@login_required
def instagram_messages(request):
    """Main messages page with all conversations"""
    # Get all users the current user has conversations with
    conversations = User.objects.filter(
        Q(sent_messages__recipient=request.user) | 
        Q(received_messages__sender=request.user)
    ).distinct().annotate(
        last_message_time=Max('received_messages__created_at'),
        unread_count=Count(
            Case(
                When(received_messages__sender=request.user, 
                     received_messages__is_read=False, 
                     then=1),
                output_field=IntegerField()
            )
        )
    ).order_by('-last_message_time')
    
    return render(request, 'shoutouts/instagram_messages.html', {
        'conversations': conversations,
        'selected_user': None,
    })

@login_required
def conversation_view(request, user_id):
    """View for a specific conversation"""
    other_user = get_object_or_404(User, id=user_id)
    
    # Mark messages as read
    PrivateMessage.objects.filter(
        sender=other_user,
        recipient=request.user,
        is_read=False
    ).update(is_read=True)
    
    # Get all users the current user has conversations with
    conversations = User.objects.filter(
        Q(sent_messages__recipient=request.user) | 
        Q(received_messages__sender=request.user)
    ).distinct().annotate(
        last_message_time=Max('received_messages__created_at'),
        unread_count=Count(
            Case(
                When(received_messages__sender=request.user, 
                     received_messages__is_read=False, 
                     then=1),
                output_field=IntegerField()
            )
        )
    ).order_by('-last_message_time')
    
    return render(request, 'shoutouts/instagram_messages.html', {
        'conversations': conversations,
        'selected_user': other_user,
    })

@login_required
def get_conversations(request):
    """Get all conversations for sidebar"""
    # Get unique conversation partners
    sent_to = User.objects.filter(
        received_messages__sender=request.user
    ).distinct()
    
    received_from = User.objects.filter(
        sent_messages__recipient=request.user
    ).distinct()
    
    all_users = (sent_to | received_from).distinct()
    
    conversations_data = []
    for user in all_users:
        # Get last message
        last_message = PrivateMessage.objects.filter(
            Q(sender=request.user, recipient=user) | 
            Q(sender=user, recipient=request.user)
        ).order_by('-created_at').first()
        
        # Count unread messages
        unread_count = PrivateMessage.objects.filter(
            sender=user,
            recipient=request.user,
            is_read=False
        ).count()
        
        conversations_data.append({
            'user': {
                'id': user.id,
                'username': user.username,
                'avatar': user.profile_image.url if user.profile_image else None,
            },
            'last_message': {
                'id': str(last_message.id) if last_message else None,
                'text': last_message.message if last_message else '',
                'type': last_message.message_type if last_message else 'text',
                'time_ago': last_message.time_ago if last_message else '',
                'sender_id': last_message.sender.id if last_message else None,
            } if last_message else None,
            'unread_count': unread_count,
            'has_unread': unread_count > 0,
        })
    
    # Sort by last message time
    conversations_data.sort(key=lambda x: x['last_message']['time_ago'] if x['last_message'] else '', reverse=True)
    
    return JsonResponse({
        'success': True,
        'conversations': conversations_data
    })

@login_required
@csrf_exempt
def send_enhanced_message(request, user_id):
    """Send enhanced message with images, emojis, likes"""
    if request.method == 'POST':
        try:
            recipient = get_object_or_404(User, id=user_id)
            
            # Handle JSON data
            if request.content_type == 'application/json':
                data = json.loads(request.body)
                message_type = data.get('type', 'text')
                message_text = data.get('message', '').strip()
            else:
                # Handle form data
                message_type = request.POST.get('type', 'text')
                message_text = request.POST.get('message', '').strip()
            
            message = PrivateMessage.objects.create(
                sender=request.user,
                recipient=recipient,
                message_type=message_type,
                message=message_text
            )
            
            # Handle image upload
            if 'image' in request.FILES:
                image_file = request.FILES['image']
                message.image.save(
                    f"message_{message.id}_{image_file.name}",
                    image_file
                )
                message.save()
            
            # Handle voice message
            if 'voice' in request.FILES:
                voice_file = request.FILES['voice']
                message.voice_message.save(
                    f"voice_{message.id}_{voice_file.name}",
                    voice_file
                )
                message.save()
            
            # Create notification
           
            return JsonResponse({
                'success': True,
                'message': {
                    'id': str(message.id),
                    'type': message.message_type,
                    'text': message.message,
                    'image_url': message.image.url if message.image else None,
                    'voice_url': message.voice_message.url if message.voice_message else None,
                    'sender': {
                        'id': message.sender.id,
                        'username': message.sender.username,
                        'avatar': message.sender.profile_image.url if hasattr(message.sender, 'profile_image') and message.sender.profile_image else None,
                    },
                    'created_at': message.created_at.isoformat(),
                    'time_ago': message.time_ago,
                    'display_time': message.display_time,
                    'is_liked': message.is_liked,
                    'like_count': message.likes.count(),
                }
            })
            
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)}, status=500)
    
    return JsonResponse({'success': False, 'error': 'Invalid request method'})

@login_required
def like_message(request, message_id):
    """Like/unlike a message"""
    message = get_object_or_404(PrivateMessage, id=message_id)
    
    # Check if user has already liked
    existing_like = MessageLike.objects.filter(message=message, user=request.user).first()
    
    if existing_like:
        # Unlike
        existing_like.delete()
        is_liked = False
    else:
        # Like
        MessageLike.objects.create(message=message, user=request.user)
        is_liked = True@login_required
def like_message(request, message_id):
    """Like/unlike a message"""
    message = get_object_or_404(PrivateMessage, id=message_id)
    
    # First check if we're using the new reaction system
    try:
        from .models import MessageReaction
        
        # Check if user has already reacted with heart
        existing_reaction = MessageReaction.objects.filter(
            message=message, 
            user=request.user, 
            emoji='❤️'
        ).first()
        
        if existing_reaction:
            # Unlike - remove heart reaction
            existing_reaction.delete()
            is_liked = False
        else:
            # Like - add heart reaction
            MessageReaction.objects.create(
                message=message,
                user=request.user,
                emoji='❤️'
            )
            is_liked = True
        
        # Get updated reactions count for heart
        heart_count = MessageReaction.objects.filter(
            message=message, 
            emoji='❤️'
        ).count()
        
        return JsonResponse({
            'success': True,
            'is_liked': is_liked,
            'like_count': heart_count  # Use reaction count instead of old likes
        })
        
    except Exception as e:
        print(f"Using old like system: {e}")
        # Fall back to old system if MessageReaction doesn't exist
        existing_like = MessageLike.objects.filter(message=message, user=request.user).first()
        
        if existing_like:
            # Unlike
            existing_like.delete()
            is_liked = False
        else:
            # Like
            MessageLike.objects.create(message=message, user=request.user)
            is_liked = True
        
        # Update message like status
        message.is_liked = is_liked
        message.save()
        
        return JsonResponse({
            'success': True,
            'is_liked': is_liked,
            'like_count': message.likes.count()
        })
@login_required
def get_conversation_messages(request, user_id):
    """Get messages for conversation (AJAX)"""
    other_user = get_object_or_404(User, id=user_id)
    last_message_id = request.GET.get('last', '')
    
    # Build query
    query = Q(sender=request.user, recipient=other_user) | Q(sender=other_user, recipient=request.user)
    
    if last_message_id:
        try:
            last_message = PrivateMessage.objects.get(id=last_message_id)
            query &= Q(created_at__gt=last_message.created_at)
        except PrivateMessage.DoesNotExist:
            pass
    
    messages = PrivateMessage.objects.filter(query).order_by('created_at')
    
    messages_data = []
    for msg in messages:
        # Get gif_url if message type is gif
        gif_url = None
        if msg.message_type == 'gif' and hasattr(msg, 'gif_url'):
            gif_url = msg.gif_url
        
        # Get sticker_url if message type is sticker
        sticker_url = None
        if msg.message_type == 'sticker' and hasattr(msg, 'sticker_code'):
            sticker_url = f"/static/stickers/{msg.sticker_code}.png" if msg.sticker_code else None
        
        # GET REACTIONS FOR THIS MESSAGE
        reactions = {}
        try:
            # Check if MessageReaction model exists
            from django.db.models import Count
            from .models import MessageReaction
            
            # Get all reactions for this message
            reaction_queryset = MessageReaction.objects.filter(message=msg)
            
            # Group by emoji and count
            from collections import defaultdict
            reaction_dict = defaultdict(lambda: {'count': 0, 'users': []})
            
            for reaction in reaction_queryset.select_related('user'):
                emoji = reaction.emoji
                reaction_dict[emoji]['count'] += 1
                # Only store first 3 users
                if len(reaction_dict[emoji]['users']) < 3:
                    reaction_dict[emoji]['users'].append({
                        'id': reaction.user.id,
                        'username': reaction.user.username
                    })
            
            # Convert to regular dict
            reactions = dict(reaction_dict)
            
        except Exception as e:
            print(f"Error getting reactions: {e}")
            # If error, reactions will be empty dict
        
        # Check if current user liked this message
        user_liked = False
        try:
            if hasattr(msg, 'message_reactions'):
                user_liked = msg.message_reactions.filter(
                    user=request.user, 
                    emoji='❤️'
                ).exists()
        except:
            pass
        
        messages_data.append({
            'id': str(msg.id),
            'type': msg.message_type,
            'text': msg.message,
            'image_url': msg.image.url if msg.image else None,
            'voice_url': msg.voice_message.url if msg.voice_message else None,
            'gif_url': gif_url,
            'sticker_url': sticker_url,
            'sender': {
                'id': msg.sender.id,
                'username': msg.sender.username,
                'avatar': msg.sender.profile_image.url if hasattr(msg.sender, 'profile_image') and msg.sender.profile_image else None,
            },
            'created_at': msg.created_at.isoformat(),
            'time_ago': msg.time_ago,
            'display_time': msg.display_time,
            'is_liked': user_liked,  # Use reaction-based like
            'like_count': msg.likes.count() if hasattr(msg, 'likes') else 0,
            'reactions': reactions,  # THIS IS IMPORTANT - ADD REACTIONS
            'is_sender': msg.sender == request.user,
            'is_read': msg.is_read,
        })
    
    return JsonResponse({'success': True, 'messages': messages_data})

@login_required
def delete_message(request, message_id):
    """Delete a message (only for sender)"""
    message = get_object_or_404(PrivateMessage, id=message_id, sender=request.user)
    message.delete()
    return JsonResponse({'success': True})

@login_required
def unsend_message(request, message_id):
    """Unsend a message (remove for both users)"""
    message = get_object_or_404(PrivateMessage, id=message_id, sender=request.user)
    message.delete()  # This removes it completely
    return JsonResponse({'success': True})



@login_required
def upload_message_image(request):
    """Upload image for message"""
    if request.method == 'POST' and request.FILES.get('image'):
        image_file = request.FILES['image']
        
        # Validate image size (max 10MB)
        if image_file.size > 10 * 1024 * 1024:
            return JsonResponse({'success': False, 'error': 'Image too large (max 10MB)'})
        
        # Validate file type
        if not image_file.content_type.startswith('image/'):
            return JsonResponse({'success': False, 'error': 'Invalid image format'})
        
        # Save image
        filename = f"temp_{request.user.id}_{int(time.time())}_{image_file.name}"
        path = default_storage.save(f'message_images/{filename}', image_file)
        url = default_storage.url(path)
        
        return JsonResponse({
            'success': True,
            'url': url,
            'filename': filename
        })
    
    return JsonResponse({'success': False, 'error': 'No image provided'})

# Typing indicators
typing_users = {}  # Store typing status in memory

@login_required
def typing_indicator(request, user_id):
    """Handle typing indicator"""
    if request.method == 'POST':
        # Store that user is typing
        typing_users[f"{request.user.id}_{user_id}"] = {
            'timestamp': time.time(),
            'user_id': request.user.id
        }
        return JsonResponse({'success': True})
    return JsonResponse({'success': False})

@login_required
def typing_status(request, user_id):
    """Check if other user is typing"""
    # Clean old typing indicators (older than 3 seconds)
    current_time = time.time()
    to_delete = []
    for key, data in typing_users.items():
        if current_time - data['timestamp'] > 3:
            to_delete.append(key)
    
    for key in to_delete:
        del typing_users[key]
    
    # Check if other user is typing to current user
    is_typing = False
    other_user_key = f"{user_id}_{request.user.id}"
    if other_user_key in typing_users:
        if current_time - typing_users[other_user_key]['timestamp'] <= 3:
            is_typing = True
    
    return JsonResponse({
        'success': True,
        'is_typing': is_typing,
        'user_id': user_id
    })
@login_required
def unsend_message(request, message_id):
    """Unsend a message (remove for both users)"""
    try:
        message = PrivateMessage.objects.get(id=message_id, sender=request.user)
        message.delete()
        return JsonResponse({'success': True})
    except PrivateMessage.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Message not found or not authorized'})
# views.py - Enhanced with all features
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponse
from django.db.models import Q, Count, Max, Case, When, IntegerField, F, Subquery, OuterRef
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from django.conf import settings
import json
import time
import os
from datetime import datetime, timedelta
from .models import User, PrivateMessage, MessageLike, MessageReaction, CallLog, Sticker, StickerPack
import uuid
import mimetypes
from django.core.serializers.json import DjangoJSONEncoder
import requests
from PIL import Image
import io

# Typing indicators storage
typing_users = {}
active_calls = {}  # Store active WebRTC calls

@login_required
def instagram_messages(request):
    """Main messages page with all conversations"""
    # Get all users the current user has conversations with
    conversations = User.objects.filter(
        Q(sent_messages__recipient=request.user) | 
        Q(received_messages__sender=request.user)
    ).exclude(id=request.user.id).distinct().annotate(
        last_message_time=Max('received_messages__created_at'),
        unread_count=Count(
            Case(
                When(received_messages__sender=request.user, 
                     received_messages__is_read=False, 
                     then=1),
                output_field=IntegerField()
            )
        ),
        last_message_preview=Subquery(
            PrivateMessage.objects.filter(
                Q(sender=request.user, recipient=OuterRef('pk')) | 
                Q(sender=OuterRef('pk'), recipient=request.user)
            ).order_by('-created_at').values('message')[:1]
        )
    ).order_by('-last_message_time')
    
    # Get recent stickers
    recent_stickers = Sticker.objects.filter(pack__is_free=True)[:20]
    
    # Get user's sticker packs
    user_sticker_packs = StickerPack.objects.filter(is_free=True)[:5]
    
    return render(request, 'shoutouts/instagram_messages.html', {
        'conversations': conversations,
        'selected_user': None,
        'recent_stickers': recent_stickers,
        'user_sticker_packs': user_sticker_packs,
    })

@login_required
def conversation_view(request, user_id):
    """View for a specific conversation"""
    other_user = get_object_or_404(User, id=user_id)
    
    # Mark messages as read
    PrivateMessage.objects.filter(
        sender=other_user,
        recipient=request.user,
        is_read=False
    ).update(is_read=True)
    
    # Get all users the current user has conversations with
    conversations = User.objects.filter(
        Q(sent_messages__recipient=request.user) | 
        Q(received_messages__sender=request.user)
    ).exclude(id=request.user.id).distinct().annotate(
        last_message_time=Max('received_messages__created_at'),
        unread_count=Count(
            Case(
                When(received_messages__sender=request.user, 
                     received_messages__is_read=False, 
                     then=1),
                output_field=IntegerField()
            )
        )
    ).order_by('-last_message_time')
    Notification.objects.create(
                user=other_user,
                sender=request.user,
                notification_type='message',
                message=f"{request.user.username} sent you a message"
            )
    
    # Get recent stickers
    recent_stickers = Sticker.objects.filter(pack__is_free=True)[:20]
    
    # Get user's sticker packs
    user_sticker_packs = StickerPack.objects.filter(is_free=True)[:5]
    
    # Get call history with this user
    call_history = CallLog.objects.filter(
        (Q(caller=request.user, receiver=other_user) | 
         Q(caller=other_user, receiver=request.user))
    ).order_by('-started_at')[:10]
    
    return render(request, 'shoutouts/instagram_messages.html', {
        'conversations': conversations,
        'selected_user': other_user,
        'call_history': call_history,
        'recent_stickers': recent_stickers,
        'user_sticker_packs': user_sticker_packs,
    })

@login_required
@csrf_exempt
def send_enhanced_message(request, user_id):
    """Send enhanced message with all types"""
    if request.method == 'POST':
        try:
            recipient = get_object_or_404(User, id=user_id)
            
            # Get message data
            message_type = request.POST.get('type', 'text')
            message_text = request.POST.get('message', '').strip()
            reply_to_id = request.POST.get('reply_to', None)
            
            # Create message
            message = PrivateMessage.objects.create(
                sender=request.user,
                recipient=recipient,
                message_type=message_type,
                message=message_text
            )
            
            # Handle reply
            if reply_to_id:
                try:
                    reply_to = PrivateMessage.objects.get(id=reply_to_id)
                    message.reply_to = reply_to
                    message.save()
                except PrivateMessage.DoesNotExist:
                    pass
            
            # Handle image upload
            if 'image' in request.FILES:
                image_file = request.FILES['image']
                # Resize image if too large
                img = Image.open(image_file)
                if img.height > 2000 or img.width > 2000:
                    img.thumbnail((2000, 2000))
                    img_io = io.BytesIO()
                    img.save(img_io, format=img.format)
                    image_file = ContentFile(img_io.getvalue(), name=image_file.name)
                
                message.image.save(
                    f"message_{message.id}_{image_file.name}",
                    image_file
                )
                message.save()
            
            # Handle voice message
            if 'voice' in request.FILES:
                voice_file = request.FILES['voice']
                message.voice_message.save(
                    f"voice_{message.id}_{voice_file.name}",
                    voice_file
                )
                message.save()
            
            # Handle file upload
            if 'file' in request.FILES:
                file_file = request.FILES['file']
                message.file.save(
                    f"file_{message.id}_{file_file.name}",
                    file_file
                )
                message.save()
            
            # Handle sticker
            sticker_code = request.POST.get('sticker', None)
            if sticker_code:
                try:
                    sticker = Sticker.objects.get(code=sticker_code)
                    message.sticker = sticker_code
                    message.save()
                except Sticker.DoesNotExist:
                    pass
            
            # Handle GIF
            gif_url = request.POST.get('gif_url', None)
            if gif_url:
                message.gif_url = gif_url
                message.save()
            
            # Handle location
            location_lat = request.POST.get('location_lat', None)
            location_lng = request.POST.get('location_lng', None)
            location_name = request.POST.get('location_name', None)
            if location_lat and location_lng:
                message.location_lat = float(location_lat)
                message.location_lng = float(location_lng)
                message.location_name = location_name
                message.save()
            
            # Handle contact
            contact_info = request.POST.get('contact_info', None)
            if contact_info:
                try:
                    message.contact_info = json.loads(contact_info)
                    message.save()
                except:
                    pass
            
            # Prepare response data
            message_data = {
                'id': str(message.id),
                'type': message.message_type,
                'text': message.message,
                'image_url': message.image.url if message.image else None,
                'voice_url': message.voice_message.url if message.voice_message else None,
                'file_url': message.file.url if message.file else None,
                'file_name': message.file_name,
                'file_size': message.file_size,
                'sticker': message.sticker,
                'gif_url': message.gif_url,
                'location': {
                    'lat': message.location_lat,
                    'lng': message.location_lng,
                    'name': message.location_name,
                } if message.location_lat else None,
                'contact_info': message.contact_info,
                'reply_to': str(message.reply_to.id) if message.reply_to else None,
                'sender': {
                    'id': message.sender.id,
                    'username': message.sender.username,
                    'avatar': message.sender.profile_image.url if hasattr(message.sender, 'profile_image') and message.sender.profile_image else None,
                },
                'created_at': message.created_at.isoformat(),
                'time_ago': message.time_ago,
                'display_time': message.display_time,
                'is_liked': message.is_liked,
                'like_count': message.likes.count(),
                'reactions': get_message_reactions(message),
            }
            
            return JsonResponse({
                'success': True,
                'message': message_data
            })
            
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)}, status=500)
    
    return JsonResponse({'success': False, 'error': 'Invalid request method'})

@login_required
@require_POST
def react_to_message(request, message_id):
    """Add emoji reaction to message"""
    message = get_object_or_404(PrivateMessage, id=message_id)
    reaction = request.POST.get('reaction', '❤️')
    
    # Check if user already reacted with this emoji
    existing_reaction = MessageReaction.objects.filter(
        message=message, 
        user=request.user,
        reaction=reaction
    ).first()
    
    if existing_reaction:
        # Remove reaction
        existing_reaction.delete()
        action = 'removed'
    else:
        # Add reaction
        MessageReaction.objects.create(
            message=message,
            user=request.user,
            reaction=reaction
        )
        action = 'added'
    
    # Get updated reactions
    reactions = get_message_reactions(message)
    
    return JsonResponse({
        'success': True,
        'action': action,
        'reactions': reactions,
        'reaction_count': len(reactions)
    })

def get_message_reactions(message):
    """Get all reactions for a message grouped by emoji"""
    reactions = MessageReaction.objects.filter(message=message)
    reaction_data = {}
    
    for reaction in reactions:
        if reaction.reaction not in reaction_data:
            reaction_data[reaction.reaction] = {
                'count': 0,
                'users': []
            }
        reaction_data[reaction.reaction]['count'] += 1
        reaction_data[reaction.reaction]['users'].append({
            'id': reaction.user.id,
            'username': reaction.user.username,
            'avatar': reaction.user.profile_image.url if hasattr(reaction.user, 'profile_image') and reaction.user.profile_image else None,
        })
    
    return reaction_data
'''''
@login_required
@require_POST
def start_call(request, user_id):
    """Start a voice or video call"""
    receiver = get_object_or_404(User, id=user_id)
    call_type = request.POST.get('call_type', 'voice')
    
    # Check if receiver is already in a call
    if f"{receiver.id}" in active_calls:
        return JsonResponse({
            'success': False,
            'error': 'User is currently in another call'
        })
    
    # Create call log
    call = CallLog.objects.create(
        caller=request.user,
        receiver=receiver,
        call_type=call_type,
        status='missed',  # Will update when answered
        started_at=timezone.now()
    )
    
    # Generate WebRTC offer (simplified)
    # In a real app, you'd use a WebRTC signaling server
    call_data = {
        'call_id': str(call.id),
        'caller': {
            'id': request.user.id,
            'username': request.user.username,
        },
        'receiver': {
            'id': receiver.id,
            'username': receiver.username,
        },
        'call_type': call_type,
        'timestamp': timezone.now().isoformat(),
    }
    
    # Store active call
    active_calls[str(call.id)] = {
        'caller_id': request.user.id,
        'receiver_id': receiver.id,
        'call_type': call_type,
        'started_at': timezone.now(),
        'status': 'ringing'
    }
    
    return JsonResponse({
        'success': True,
        'call': call_data,
        'webrtc_offer': 'webrtc-offer-placeholder'  # Replace with actual WebRTC offer
    })

@login_required
@require_POST
def answer_call(request, call_id):
    """Answer an incoming call"""
    call = get_object_or_404(CallLog, id=call_id, receiver=request.user)
    
    # Update call status
    call.status = 'answered'
    call.save()
    
    # Update active call
    if call_id in active_calls:
        active_calls[call_id]['status'] = 'answered'
        active_calls[call_id]['answered_at'] = timezone.now()
    
    return JsonResponse({
        'success': True,
        'webrtc_answer': 'webrtc-answer-placeholder'  # Replace with actual WebRTC answer
    })

@login_required
@require_POST
def end_call(request, call_id):
    """End a call"""
    call = get_object_or_404(CallLog, id=call_id)
    
    # Check if user is part of this call
    if call.caller != request.user and call.receiver != request.user:
        return JsonResponse({'success': False, 'error': 'Not authorized'})
    
    # Update call duration
    call.ended_at = timezone.now()
    if call.started_at:
        call.duration = int((call.ended_at - call.started_at).total_seconds())
    call.save()
    
    # Remove from active calls
    if call_id in active_calls:
        del active_calls[call_id]
    
    return JsonResponse({'success': True, 'duration': call.duration})

@login_required
def get_stickers(request):
    """Get available stickers"""
    pack_id = request.GET.get('pack_id', None)
    
    if pack_id:
        stickers = Sticker.objects.filter(pack_id=pack_id)
    else:
        stickers = Sticker.objects.filter(pack__is_free=True)[:50]
    
    stickers_data = []
    for sticker in stickers:
        stickers_data.append({
            'id': sticker.id,
            'code': sticker.code,
            'name': sticker.name,
            'url': sticker.image.url,
            'pack': sticker.pack.name
        })
    
    return JsonResponse({
        'success': True,
        'stickers': stickers_data
    })
    '''

@login_required
def search_gifs(request):
    """Search for GIFs (using GIPHY or similar)"""
    query = request.GET.get('q', '')
    
    # Note: In production, use GIPHY API with your API key
    # This is a mock implementation
    mock_gifs = [
        {'url': 'https://media.giphy.com/media/l0MYt5jPR6QX5pnqM/giphy.gif', 'title': 'Hello'},
        {'url': 'https://media.giphy.com/media/26tknCqiJrBQG6DrC/giphy.gif', 'title': 'Laughing'},
        {'url': 'https://media.giphy.com/media/l0MYC0LajbaPoEADu/giphy.gif', 'title': 'Love'},
        {'url': 'https://media.giphy.com/media/3o7TKsQ8gTp3WqXq1q/giphy.gif', 'title': 'Wow'},
    ]
    
    if query:
        filtered_gifs = [gif for gif in mock_gifs if query.lower() in gif['title'].lower()]
    else:
        filtered_gifs = mock_gifs
    
    return JsonResponse({
        'success': True,
        'gifs': filtered_gifs[:20]
    })

@login_required
def get_call_history(request, user_id=None):
    """Get call history with a specific user or all"""
    if user_id:
        other_user = get_object_or_404(User, id=user_id)
        calls = CallLog.objects.filter(
            (Q(caller=request.user, receiver=other_user) | 
             Q(caller=other_user, receiver=request.user))
        ).order_by('-started_at')
    else:
        calls = CallLog.objects.filter(
            Q(caller=request.user) | Q(receiver=request.user)
        ).order_by('-started_at')
    
    calls_data = []
    for call in calls:
        calls_data.append({
            'id': str(call.id),
            'call_type': call.call_type,
            'status': call.status,
            'duration': call.duration,
            'started_at': call.started_at.isoformat(),
            'other_user': {
                'id': call.receiver.id if call.caller == request.user else call.caller.id,
                'username': call.receiver.username if call.caller == request.user else call.caller.username,
                'avatar': (call.receiver.profile_image.url if call.caller == request.user else call.caller.profile_image.url) 
                          if hasattr(call.receiver if call.caller == request.user else call.caller, 'profile_image') else None,
            },
            'direction': 'outgoing' if call.caller == request.user else 'incoming'
        })
    
    return JsonResponse({
        'success': True,
        'calls': calls_data
    })

@login_required
def message_info(request, message_id):
    """Get detailed info about a message (read receipts, reactions, etc.)"""
    message = get_object_or_404(PrivateMessage, id=message_id)
    
    # Check if user is authorized to see this message
    if message.sender != request.user and message.recipient != request.user:
        return JsonResponse({'success': False, 'error': 'Not authorized'})
    
    # Get read receipts
    read_at = None
    if message.is_read and message.sender != request.user:
        # Get when it was read (simplified - in real app, track read time)
        read_at = message.updated_at.isoformat()
    
    # Get reactions
    reactions = get_message_reactions(message)
    
    # Get reply chain if exists
    reply_chain = []
    if message.reply_to:
        current = message.reply_to
        while current and len(reply_chain) < 5:  # Limit chain depth
            reply_chain.append({
                'id': str(current.id),
                'sender': current.sender.username,
                'message': current.message if current.message_type == 'text' else f"[{current.get_message_type_display()}]",
                'type': current.message_type
            })
            current = current.reply_to
    
    return JsonResponse({
        'success': True,
        'message': {
            'id': str(message.id),
            'type': message.message_type,
            'text': message.message,
            'sender': message.sender.username,
            'recipient': message.recipient.username,
            'created_at': message.created_at.isoformat(),
            'read_at': read_at,
            'reactions': reactions,
            'reply_chain': reply_chain,
            'is_deleted': message.is_deleted,
        }
    })

# In shoutouts/views.py


@csrf_exempt
@login_required
def forward_message(request, message_id):
    """
    Forward a message to another user
    """
    print(f"Forward request received for message {message_id}")
    
    if request.method != 'POST':
        return JsonResponse({
            'success': False,
            'error': 'Only POST method allowed'
        }, status=405)
    
    try:
        # Get the original message
        original_message = Message.objects.get(id=message_id)
        
        # Check if user has permission to forward this message
        if (original_message.sender != request.user and 
            original_message.receiver != request.user):
            return JsonResponse({
                'success': False,
                'error': 'You do not have permission to forward this message'
            }, status=403)
        
        # Get recipient ID from request
        recipient_id = request.POST.get('recipient_id')
        if not recipient_id:
            return JsonResponse({
                'success': False,
                'error': 'Recipient ID is required'
            }, status=400)
        
        # Get recipient user
        try:
            recipient = User.objects.get(id=recipient_id)
        except User.DoesNotExist:
            return JsonResponse({
                'success': False,
                'error': 'Recipient not found'
            }, status=404)
        
        # Get forwarded message text
        forwarded_text = request.POST.get('message', '')
        if not forwarded_text:
            # Create default forwarded text
            forwarded_text = f"Forwarded: {original_message.text[:100]}"
            if len(original_message.text) > 100:
                forwarded_text += "..."
        
        # Create the forwarded message
        forwarded_message = Message.objects.create(
            sender=request.user,
            receiver=recipient,
            text=forwarded_text,
            message_type='text',
            is_forwarded=True,
            original_message=original_message
        )
        
        # If it's an image/voice message, copy the media
        if original_message.image:
            forwarded_message.image = original_message.image
            forwarded_message.message_type = 'image'
        elif original_message.voice:
            forwarded_message.voice = original_message.voice
            forwarded_message.message_type = 'voice'
        
        forwarded_message.save()
        
        # Prepare response
        response_data = {
            'success': True,
            'message': {
                'id': forwarded_message.id,
                'text': forwarded_message.text,
                'type': forwarded_message.message_type,
                'sender': {
                    'id': request.user.id,
                    'username': request.user.username,
                    'avatar': request.user.profile_image.url if request.user.profile_image else None
                },
                'created_at': forwarded_message.created_at.isoformat(),
                'display_time': forwarded_message.get_display_time(),
                'is_forwarded': True
            }
        }
        
        # Add media URLs if present
        if forwarded_message.image:
            response_data['message']['image_url'] = forwarded_message.image.url
        elif forwarded_message.voice:
            response_data['message']['voice_url'] = forwarded_message.voice.url
        
        return JsonResponse(response_data)
        
    except Message.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Original message not found'
        }, status=404)
    except Exception as e:
        print(f"Error forwarding message: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'Server error: {str(e)}'
        }, status=500)

@login_required
def get_conversation_media(request, user_id):
    """Get all media (images, videos, files) from a conversation"""
    other_user = get_object_or_404(User, id=user_id)
    
    media_messages = PrivateMessage.objects.filter(
        (Q(sender=request.user, recipient=other_user) | 
         Q(sender=other_user, recipient=request.user)) &
        Q(message_type__in=['image', 'file', 'voice'])
    ).exclude(is_deleted=True).order_by('-created_at')
    
    media_data = []
    for msg in media_messages:
        item = {
            'id': str(msg.id),
            'type': msg.message_type,
            'created_at': msg.created_at.isoformat(),
            'sender': msg.sender.username,
        }
        
        if msg.message_type == 'image' and msg.image:
            item['url'] = msg.image.url
            item['thumbnail'] = msg.image.url  # In production, create thumbnails
        elif msg.message_type == 'file' and msg.file:
            item['url'] = msg.file.url
            item['file_name'] = msg.file_name
            item['file_size'] = msg.file_size
        elif msg.message_type == 'voice' and msg.voice_message:
            item['url'] = msg.voice_message.url
            item['duration'] = 30  # In production, extract duration from audio file
        
        media_data.append(item)
    
    return JsonResponse({
        'success': True,
        'media': media_data
    })

# Keep your existing functions for typing indicators, likes, etc.
# They should work with the updated model   

@login_required
def get_stickers(request):
    """Get available stickers"""
    # Placeholder - in real app, fetch from database
    stickers = [
        {'code': 'like', 'url': '/static/stickers/like.png', 'name': 'Like'},
        {'code': 'heart', 'url': '/static/stickers/heart.png', 'name': 'Heart'},
        {'code': 'laugh', 'url': '/static/stickers/laugh.png', 'name': 'Laugh'},
    ]
    
    return JsonResponse({'success': True, 'stickers': stickers})

@login_required
def search_gifs(request):
    """Search GIFs (proxy to Tenor API)"""
    query = request.GET.get('q', '')
    
    try:
        # You'll need to get a Tenor API key from https://tenor.com/developer/keyregistration
        api_key = 'YOUR_TENOR_API_KEY'  # Replace with your key
        
        if query:
            url = f'https://tenor.googleapis.com/v2/search?q={query}&key={api_key}&limit=10'
        else:
            url = f'https://tenor.googleapis.com/v2/featured?key={api_key}&limit=10'
        
        # In production, you should proxy through your server
        response = requests.get(url)
        data = response.json()
        
        gifs = []
        for result in data.get('results', []):
            gifs.append({
                'url': result['media_formats']['gif']['url'],
                'title': result['content_description'],
                'preview': result['media_formats']['tinygif']['url']
            })
        
        return JsonResponse({'success': True, 'gifs': gifs})
        
    except Exception as e:
        print(f"Error fetching GIFs: {e}")
        # Fallback to sample GIFs
        return JsonResponse({
            'success': True,
            'gifs': [
                {'url': 'https://media.giphy.com/media/3o7aCTPPm4OHfRLSH6/giphy.gif', 'title': 'Happy'},
                {'url': 'https://media.giphy.com/media/26tknCqiJrBQG6DrC/giphy.gif', 'title': 'Laugh'},
                {'url': 'https://media.giphy.com/media/l0MYt5jPR6QX5pnqM/giphy.gif', 'title': 'Love'},
            ]
        })

@login_required
def get_media(request, user_id):
    """Get media shared in conversation"""
    other_user = get_object_or_404(User, id=user_id)
    
    # Get all messages with media
    messages = PrivateMessage.objects.filter(
        (Q(sender=request.user, recipient=other_user) | 
         Q(sender=other_user, recipient=request.user)),
        Q(image__isnull=False) | Q(voice_message__isnull=False)
    ).order_by('-created_at')
    
    media_items = []
    for msg in messages:
        if msg.image:
            media_items.append({
                'type': 'image',
                'url': msg.image.url,
                'created_at': msg.created_at.isoformat()
            })
        elif msg.voice_message:
            media_items.append({
                'type': 'voice',
                'url': msg.voice_message.url,
                'created_at': msg.created_at.isoformat()
            })
    
    return JsonResponse({'success': True, 'media': media_items})  
#stasssssssssssssssssssssssssssssss
# # views.py - Add these API endpoints
from django.http import JsonResponse

@login_required
def api_stats(request):
    """API endpoint for dashboard statistics"""
    user = request.user
    
    # Calculate stats
    stats = {
        'success': True,
        'statistics': {
            'total_shoutouts': user.sent_shoutouts.count(),
            'shoutouts_received': ShoutOutRecipient.objects.filter(recipient=user).count(),
            'reactions_received': Reaction.objects.filter(shoutout__sender=user).count(),
            'reactions_given': Reaction.objects.filter(user=user).count(),
            'comments_received': Comment.objects.filter(shoutout__sender=user).count(),
            'comments_made': Comment.objects.filter(user=user).count(),
            'user_rank': get_user_rank(user),  # You'll need to implement this
        }
    }
    
    return JsonResponse(stats)

@login_required
def api_leaderboard(request):
    """API endpoint for leaderboard data"""
    time = request.GET.get('time', 'week')
    

    
    # Get leaderboard data (simplified version)
    users = User.objects.annotate(
        total_score=(
            Count('sent_shoutouts') * 10 +
            Count('shoutoutrecipient') * 5 +
            Count('reaction') * 2
        )
    ).order_by('-total_score')[:10]
    
    leaderboard_data = []
    for index, user in enumerate(users, start=1):
        leaderboard_data.append({
            'rank': index,
            'username': user.username,
            'avatar_url': user.profile_image.url if user.profile_image else None,
            'shoutouts_sent': user.sent_shoutouts.count(),
            'reactions_received': Reaction.objects.filter(shoutout__sender=user).count(),
            'comments_received': Comment.objects.filter(shoutout__sender=user).count(),
            'total_score': user.total_score,
            'is_current_user': user == request.user,
            'user_id': user.id,
        })
    
    return JsonResponse({
        'success': True,
        'leaderboard': leaderboard_data
    })    
#leader
# views.py
# views.py - UPDATED leaderboard function
from django.db.models import Count, Q, Sum, Case, When, Value, IntegerField
from django.db.models.functions import Coalesce

@login_required
def leaderboard(request):
    # Get time filter from request
    department = request.GET.get('department')
    time_filter = request.GET.get('time', 'all')  # all, week, month, year
    
    # Calculate date ranges
    now = timezone.now()
    if time_filter == 'week':
        start_date = now - timedelta(days=7)
    elif time_filter == 'month':
        start_date = now - timedelta(days=30)
    elif time_filter == 'year':
        start_date = now - timedelta(days=365)
    else:
        start_date = None
    
    # Get all active users
    users_qs = User.objects.filter(
    is_active=True,
    is_staff=False,
    is_superuser=False
)
    if department:
        users_qs = users_qs.filter(department=department)
    
    # Apply time filter if specified
    if start_date:
        # Filter users who have activity since start_date
        active_user_ids = set()
        
        # Users who sent shoutouts
        active_user_ids.update(
            ShoutOut.objects.filter(created_at__gte=start_date)
            .values_list('sender_id', flat=True)
            .distinct()
        )
        
        # Users who received shoutouts
        active_user_ids.update(
            ShoutOutRecipient.objects.filter(shoutout__created_at__gte=start_date)
            .values_list('recipient_id', flat=True)
            .distinct()
        )
        
        # Users who gave reactions
        active_user_ids.update(
            Reaction.objects.filter(created_at__gte=start_date)
            .values_list('user_id', flat=True)
            .distinct()
        )
        
        # Users who made comments
        active_user_ids.update(
            Comment.objects.filter(created_at__gte=start_date)
            .values_list('user_id', flat=True)
            .distinct()
        )
        
        # Users who liked comments
        active_user_ids.update(
            CommentLike.objects.filter(created_at__gte=start_date)
            .values_list('user_id', flat=True)
            .distinct()
        )
        
        # Filter users
        users_qs = users_qs.filter(id__in=active_user_ids)
    
    # Get users with annotated counts
    users = []
    for user in users_qs:
        # Get counts for this user
        shoutouts_sent = ShoutOut.objects.filter(sender=user)
        shoutouts_received = ShoutOutRecipient.objects.filter(recipient=user)
        reactions_given = Reaction.objects.filter(user=user)
        reactions_received = Reaction.objects.filter(shoutout__sender=user)
        comments_made = Comment.objects.filter(user=user)
        comment_likes_given = CommentLike.objects.filter(user=user)
        comment_likes_received = CommentLike.objects.filter(comment__user=user)
        
        
        # Apply time filter to counts
        if start_date:
            shoutouts_sent = shoutouts_sent.filter(created_at__gte=start_date)
            shoutouts_received = shoutouts_received.filter(shoutout__created_at__gte=start_date)
            reactions_given = reactions_given.filter(created_at__gte=start_date)
            reactions_received = reactions_received.filter(created_at__gte=start_date)
            comments_made = comments_made.filter(created_at__gte=start_date)
            comment_likes_given = comment_likes_given.filter(created_at__gte=start_date)
            comment_likes_received = comment_likes_received.filter(created_at__gte=start_date)
            

        
        # Calculate total score
        total_score = (
            shoutouts_sent.count() * 10 +  # 10 points per shoutout sent
            shoutouts_received.count() * 5 +  # 5 points per shoutout received
            reactions_given.count() * 2 +  # 2 points per reaction given
            reactions_received.count() * 3 +  # 3 points per reaction received
            comments_made.count() * 3 +  # 3 points per comment made
            comment_likes_given.count() * 1 +  # 1 point per comment like given
            comment_likes_received.count() * 2  # 2 points per comment like received
        )
        
        # Create user dict with stats
        user_dict = {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'profile_image': user.profile_image,
            'shoutouts_sent': shoutouts_sent.count(),
            'shoutouts_received': shoutouts_received.count(),
            'reactions_given': reactions_given.count(),
            'reactions_received': reactions_received.count(),
            'comments_made': comments_made.count(),
            'comment_likes_given': comment_likes_given.count(),
            'comment_likes_received': comment_likes_received.count(),
            'total_score': total_score,
            'user_obj': user,
                # Keep the user object for template
        }
        
        users.append(user_dict)
    
    # Sort by total_score descending
    users.sort(key=lambda x: x['total_score'], reverse=True)
    
    # Add ranks
    for index, user_dict in enumerate(users, start=1):
        user_dict['rank'] = index
    
    # Get user's rank
    user_rank = None
    for user_dict in users:
        if user_dict['user_obj'] == request.user:
            user_rank = user_dict['rank']
            break
    
    # Get top 3 for podium
    top_three = users[:3] if len(users) >= 3 else users
    
    # Get next 7 for leaderboard
    next_seven = users[3:10] if len(users) > 3 else []
    
    # Get current user stats
    current_user_stats = None
    for user_dict in users:
        if user_dict['user_obj'] == request.user:
            current_user_stats = user_dict.copy()
            break
    
    # Get achievements
    achievements = get_user_achievements(request.user)
    
    context = {
        'users': users[:50],  # Top 50 users
        'top_three': top_three,
        'next_seven': next_seven,
        'user_rank': user_rank,
        'current_user_stats': current_user_stats,
        'time_filter': time_filter,
        'achievements': achievements,
        'total_users': len(users),
    }
    
    return render(request, 'shoutouts/leaderboard.html', context)

def get_user_achievements(user):
    """Get user achievements based on their activity"""
    achievements = []
    
    # Get user counts (without time filter for achievements)
    shoutouts_sent = ShoutOut.objects.filter(sender=user).count()
    shoutouts_received = ShoutOutRecipient.objects.filter(recipient=user).count()
    reactions_given = Reaction.objects.filter(user=user).count()
    reactions_received = Reaction.objects.filter(shoutout__sender=user).count()
    comments_made = Comment.objects.filter(user=user).count()
    comment_likes_received = CommentLike.objects.filter(comment__user=user).count()
    
    # Define achievements
    achievement_definitions = [
        {
            'id': 'first_shoutout',
            'title': 'First ShoutOut',
            'description': 'Send your first shoutout',
            'icon': '🎉',
            'condition': shoutouts_sent >= 1,
            'progress': min(shoutouts_sent, 1),
            'target': 1,
        },
        {
            'id': 'shoutout_master',
            'title': 'ShoutOut Master',
            'description': 'Send 10 shoutouts',
            'icon': '🏆',
            'condition': shoutouts_sent >= 10,
            'progress': min(shoutouts_sent, 10),
            'target': 10,
        },
        {
            'id': 'popular',
            'title': 'Popular',
            'description': 'Receive 20 shoutouts',
            'icon': '⭐',
            'condition': shoutouts_received >= 20,
            'progress': min(shoutouts_received, 20),
            'target': 20,
        },
        {
            'id': 'reaction_king',
            'title': 'Reaction King',
            'description': 'Give 50 reactions',
            'icon': '👍',
            'condition': reactions_given >= 50,
            'progress': min(reactions_given, 50),
            'target': 50,
        },
        {
            'id': 'commentator',
            'title': 'Commentator',
            'description': 'Make 25 comments',
            'icon': '💬',
            'condition': comments_made >= 25,
            'progress': min(comments_made, 25),
            'target': 25,
        },
        {
            'id': 'social_butterfly',
            'title': 'Social Butterfly',
            'description': 'Get 100 reactions on your posts',
            'icon': '🦋',
            'condition': reactions_received >= 100,
            'progress': min(reactions_received, 100),
            'target': 100,
        },
        {
            'id': 'liked_comments',
            'title': 'Liked Comments',
            'description': 'Get 50 likes on your comments',
            'icon': '❤️',
            'condition': comment_likes_received >= 50,
            'progress': min(comment_likes_received, 50),
            'target': 50,
        },
        {
            'id': 'team_player',
            'title': 'Team Player',
            'description': 'Send shoutouts to 10 different people',
            'icon': '👥',
            'condition': False,  # Would need to calculate unique recipients
            'progress': 0,
            'target': 10,
        },
    ]
    
    # Calculate achievements
    for achievement in achievement_definitions:
        achievements.append({
            'id': achievement['id'],
            'title': achievement['title'],
            'description': achievement['description'],
            'icon': achievement['icon'],
            'unlocked': achievement['condition'],
            'progress': achievement['progress'],
            'target': achievement['target'],
        })
    
    return achievements
# views.py
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone
from django.db.models import Count, Sum, Q, Avg
from django.db.models.functions import ExtractHour, TruncDate, TruncWeek, TruncMonth
from datetime import datetime, timedelta
import json
from collections import defaultdict

from .models import (
    User, ShoutOut, ShoutOutRecipient, 
    Reaction, Comment, CommentLike
)

# Helper function to get user achievements
def get_user_achievements(user):
    """Calculate and return user achievements based on their activity."""
    achievements = []
    
    # Count achievements
    shoutouts_sent = user.sent_shoutouts.count()
    shoutouts_received = ShoutOutRecipient.objects.filter(recipient=user).count()
    reactions_given = Reaction.objects.filter(user=user).count()
    
    # Achievement 1: First Shoutout
    achievements.append({
        'title': 'First Shoutout',
        'description': 'Send your first shoutout',
        'icon': '🎯',
        'unlocked': shoutouts_sent >= 1,
        'progress': min(1, shoutouts_sent),
        'target': 1
    })
    
    # Achievement 2: Consistent Contributor
    achievements.append({
        'title': 'Consistent Contributor',
        'description': 'Send 10 shoutouts',
        'icon': '📊',
        'unlocked': shoutouts_sent >= 10,
        'progress': min(10, shoutouts_sent),
        'target': 10
    })
    
    # Achievement 3: Recognition Seeker
    achievements.append({
        'title': 'Recognition Seeker',
        'description': 'Receive 10 shoutouts',
        'icon': '🏆',
        'unlocked': shoutouts_received >= 10,
        'progress': min(10, shoutouts_received),
        'target': 10
    })
    
    # Achievement 4: Active Reactor
    achievements.append({
        'title': 'Active Reactor',
        'description': 'Give 20 reactions',
        'icon': '👏',
        'unlocked': reactions_given >= 20,
        'progress': min(20, reactions_given),
        'target': 20
    })
    
    # Achievement 5: Team Player
    achievements.append({
        'title': 'Team Player',
        'description': 'Send shoutouts to 5 different people',
        'icon': '🤝',
        'unlocked': False,
        'progress': 0,
        'target': 5
    })
    
    # Achievement 6: Positive Influencer
    achievements.append({
        'title': 'Positive Influencer',
        'description': 'Receive 50+ total reactions on your shoutouts',
        'icon': '💪',
        'unlocked': False,
        'progress': 0,
        'target': 50
    })
    
    # Achievement 7: Quick Responder
    achievements.append({
        'title': 'Quick Responder',
        'description': 'React to 5 shoutouts within 1 hour of posting',
        'icon': '⚡',
        'unlocked': False,
        'progress': 0,
        'target': 5
    })
    
    # Achievement 8: Community Builder
    achievements.append({
        'title': 'Community Builder',
        'description': 'Send shoutouts across 3 different departments',
        'icon': '🏢',
        'unlocked': False,
        'progress': 0,
        'target': 3
    })
    
    # Achievement 9: Feedback Champion
    achievements.append({
        'title': 'Feedback Champion',
        'description': 'Leave comments on 15 different shoutouts',
        'icon': '💬',
        'unlocked': False,
        'progress': 0,
        'target': 15
    })
    
    # Achievement 10: Top Performer
    achievements.append({
        'title': 'Top Performer',
        'description': 'Be in top 10% of shoutout senders for the month',
        'icon': '⭐',
        'unlocked': False,
        'progress': 0,
        'target': 100  # Percent
    })
    
    return achievements

# views.py
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone
from django.db.models import Count, Sum, Q, Avg, F
from django.db.models.functions import ExtractHour, TruncDate, TruncWeek, TruncMonth
from datetime import datetime, timedelta
import json
from collections import defaultdict

from .models import (
    ShoutOut, ShoutOutRecipient, Reaction, 
    Comment, CommentLike, PrivateMessage
)

# Helper function to get user achievements
def get_user_achievements(user):
    """Calculate and return user achievements based on their activity."""
    achievements = []
    
    # Count achievements
    shoutouts_sent = user.sent_shoutouts.count()
    shoutouts_received = ShoutOutRecipient.objects.filter(recipient=user).count()
    reactions_given = Reaction.objects.filter(user=user).count()
    comments_made = Comment.objects.filter(user=user).count()
    
    # Count unique recipients
    unique_recipients = ShoutOutRecipient.objects.filter(
        shoutout__sender=user
    ).values('recipient').distinct().count()
    
    # Count unique departments
    # Assuming User model has department field
    unique_depts = 0
    if hasattr(user, 'department'):
        unique_depts = ShoutOutRecipient.objects.filter(
            shoutout__sender=user
        ).values('recipient__department').distinct().count()
    
    # Achievement 1: First Shoutout
    achievements.append({
        'title': 'First Shoutout',
        'description': 'Send your first shoutout',
        'icon': '🎯',
        'unlocked': shoutouts_sent >= 1,
        'progress': min(1, shoutouts_sent),
        'target': 1
    })
    
    # Achievement 2: Consistent Contributor
    achievements.append({
        'title': 'Consistent Contributor',
        'description': 'Send 10 shoutouts',
        'icon': '📊',
        'unlocked': shoutouts_sent >= 10,
        'progress': min(10, shoutouts_sent),
        'target': 10
    })
    
    # Achievement 3: Recognition Seeker
    achievements.append({
        'title': 'Recognition Seeker',
        'description': 'Receive 10 shoutouts',
        'icon': '🏆',
        'unlocked': shoutouts_received >= 10,
        'progress': min(10, shoutouts_received),
        'target': 10
    })
    
    # Achievement 4: Active Reactor
    achievements.append({
        'title': 'Active Reactor',
        'description': 'Give 20 reactions',
        'icon': '👏',
        'unlocked': reactions_given >= 20,
        'progress': min(20, reactions_given),
        'target': 20
    })
    
    # Achievement 5: Team Player
    achievements.append({
        'title': 'Team Player',
        'description': f'Send shoutouts to {min(unique_recipients, 5)}/5 different people',
        'icon': '🤝',
        'unlocked': unique_recipients >= 5,
        'progress': min(5, unique_recipients),
        'target': 5
    })
    
    # Achievement 6: Comment Champion
    achievements.append({
        'title': 'Comment Champion',
        'description': 'Leave comments on 5 different shoutouts',
        'icon': '💬',
        'unlocked': comments_made >= 5,
        'progress': min(5, comments_made),
        'target': 5
    })
    
    # Achievement 7: Quick Responder
    achievements.append({
        'title': 'Quick Responder',
        'description': 'React to 5 shoutouts within 1 hour of posting',
        'icon': '⚡',
        'unlocked': False,  # This would need more complex logic
        'progress': 0,
        'target': 5
    })
    
    # Achievement 8: Community Builder
    achievements.append({
        'title': 'Community Builder',
        'description': f'Send shoutouts across {min(unique_depts, 3)}/3 different departments',
        'icon': '🏢',
        'unlocked': unique_depts >= 3,
        'progress': min(3, unique_depts),
        'target': 3
    })
    
    # Achievement 9: Feedback Champion
    achievements.append({
        'title': 'Feedback Champion',
        'description': 'Leave comments on 15 different shoutouts',
        'icon': '💬',
        'unlocked': comments_made >= 15,
        'progress': min(15, comments_made),
        'target': 15
    })
    
    # Achievement 10: Top Performer
    achievements.append({
        'title': 'Top Performer',
        'description': 'Be in top 10% of shoutout senders',
        'icon': '⭐',
        'unlocked': False,  # This needs comparison logic
        'progress': 0,
        'target': 100
    })
    
    return achievements
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone
from django.db.models import Count, Q
from django.db.models.functions import ExtractHour
from datetime import timedelta
from collections import defaultdict
import json

from accounts.models import User
from .models import (
    ShoutOut,
    ShoutOutRecipient,
    Reaction,
    Comment,
    CommentLike,
)
@login_required
def analytics_dashboard(request):
    user = request.user
    now = timezone.now()
    
    # Time periods
    today = now.date()
    week_ago = today - timedelta(days=7)
    month_ago = today - timedelta(days=30)
    year_ago = today - timedelta(days=365)
    
    # Determine time filter from request
    time_filter = request.GET.get('time_filter', 'week')
    
    # Define date ranges based on filter
    if time_filter == 'week':
        start_date = week_ago
    elif time_filter == 'month':
        start_date = month_ago
    elif time_filter == 'year':
        start_date = year_ago
    else:  # 'all'
        start_date = None
    
    # 1. USER STATISTICS (filtered by time if applicable)
    base_query_kwargs = {}
    received_query_kwargs = {}
    
    if start_date:
        base_query_kwargs['created_at__date__gte'] = start_date
        received_query_kwargs['shoutout__created_at__date__gte'] = start_date
    
    # Calculate user stats
    user_stats = {
        'shoutouts_sent': user.sent_shoutouts.filter(**base_query_kwargs).count(),
        'shoutouts_received': ShoutOutRecipient.objects.filter(
            recipient=user,
            **received_query_kwargs
        ).count(),
        'reactions_given': Reaction.objects.filter(
            user=user,
            **base_query_kwargs
        ).count(),
        'reactions_received': Reaction.objects.filter(
            shoutout__sender=user,
            **base_query_kwargs
        ).count(),
        'comments_made': Comment.objects.filter(
            user=user,
            **base_query_kwargs
        ).count(),
        'comments_received': Comment.objects.filter(
            shoutout__sender=user,
            **base_query_kwargs
        ).count(),
        'comment_likes_given': CommentLike.objects.filter(
            user=user,
            **base_query_kwargs
        ).count(),
        'comment_likes_received': CommentLike.objects.filter(
            comment__user=user,
            **base_query_kwargs
        ).count(),
    }
    
    # Calculate engagement rate
    total_received = user_stats['reactions_received'] + user_stats['comments_received'] + user_stats['comment_likes_received']
    total_shoutouts_sent = user_stats['shoutouts_sent']
    total_possible = total_shoutouts_sent * 5  # Assume 5 people per shoutout avg
    
    if total_possible > 0:
        engagement_rate = round((total_received / total_possible) * 100, 1)
    else:
        engagement_rate = 0.0
    
    user_stats['engagement_rate'] = engagement_rate
    
    # 2. TIME-BASED ANALYTICS
    # Daily activity for selected period or last 30 days
    days_to_show = 30 if time_filter == 'month' else 7 if time_filter == 'week' else 365 if time_filter == 'year' else 90
    
    daily_activity = []
    for i in range(days_to_show - 1, -1, -1):
        date = today - timedelta(days=i)
        
        sent = user.sent_shoutouts.filter(created_at__date=date).count()
        received = ShoutOutRecipient.objects.filter(
            recipient=user, 
            shoutout__created_at__date=date
        ).count()
        reactions = Reaction.objects.filter(
            user=user,
            created_at__date=date
        ).count()
        comments = Comment.objects.filter(
            user=user,
            created_at__date=date
        ).count()
        
        daily_activity.append({
            'date': date.strftime('%Y-%m-%d'),
            'sent': sent,
            'received': received,
            'reactions': reactions,
            'comments': comments,
            'total': sent + received + reactions + comments
        })
    
    # 3. TOP PERFORMERS (People you interact with most)
    # Top recipients of your shoutouts (filtered by time)
    recipient_filter = Q(shoutoutrecipient__shoutout__sender=user)  # CORRECTED FIELD NAME
    
    if start_date:
        recipient_filter &= Q(shoutoutrecipient__shoutout__created_at__date__gte=start_date)
    
    from django.contrib.auth import get_user_model
    User = get_user_model()
    
    top_recipients = User.objects.filter(recipient_filter).annotate(
        count=Count('shoutoutrecipient')
    ).order_by('-count').distinct()[:10]
    
    # Add profile info for each user
    for recipient in top_recipients:
        recipient.count = getattr(recipient, 'count', 0)
    
    # Top people who react to you (filtered by time)
    reactor_filter = Q(reaction__shoutout__sender=user)  # Using 'reaction' field from User model
    
    if start_date:
        reactor_filter &= Q(reaction__created_at__date__gte=start_date)
    
    top_reactors = User.objects.filter(reactor_filter).annotate(
        count=Count('reaction')
    ).order_by('-count').distinct()[:10]
    
    # Add profile info for each reactor
    for reactor in top_reactors:
        reactor.count = getattr(reactor, 'count', 0)
    
    # 4. REACTION ANALYSIS
    reaction_filter = Q(user=user) | Q(shoutout__sender=user)
    if start_date:
        reaction_filter &= Q(created_at__date__gte=start_date)
    
    reaction_stats_data = Reaction.objects.filter(reaction_filter).values('emoji').annotate(
        given=Count('id', filter=Q(user=user)),
        received=Count('id', filter=Q(shoutout__sender=user))
    ).order_by('-given', '-received')
    
    # Get all possible reactions for consistent display
    all_reactions = [
        {'emoji': '❤️', 'given': 0, 'received': 0},
        {'emoji': '👏', 'given': 0, 'received': 0},
        {'emoji': '🎉', 'given': 0, 'received': 0},
        {'emoji': '👍', 'given': 0, 'received': 0},
        {'emoji': '🤝', 'given': 0, 'received': 0},
        {'emoji': '🌟', 'given': 0, 'received': 0},
    ]
    
    # Update with actual stats
    reaction_dict = {r['emoji']: r for r in reaction_stats_data}
    for reaction in all_reactions:
        if reaction['emoji'] in reaction_dict:
            reaction['given'] = reaction_dict[reaction['emoji']]['given']
            reaction['received'] = reaction_dict[reaction['emoji']]['received']
    
    # 5. ACTIVITY TRENDS (weekly)
    weekly_trends = []
    weeks_to_show = 12 if time_filter in ['month', 'year', 'all'] else 4
    
    for i in range(weeks_to_show, -1, -1):
        week_start = today - timedelta(days=(i*7))
        week_end = week_start + timedelta(days=6)
        
        sent = user.sent_shoutouts.filter(
            created_at__date__gte=week_start,
            created_at__date__lte=week_end
        ).count()
        
        received = ShoutOutRecipient.objects.filter(
            recipient=user,
            shoutout__created_at__date__gte=week_start,
            shoutout__created_at__date__lte=week_end
        ).count()
        
        weekly_trends.append({
            'week': f"Week {week_start.strftime('%U')}",
            'sent': sent,
            'received': received,
            'total': sent + received
        })
    
    # 6. TIME OF DAY ANALYSIS
    hour_stats = defaultdict(lambda: {'sent': 0, 'received': 0, 'reactions': 0, 'comments': 0})
    
    # Get hour of day for shoutouts (filtered by time)
    shoutouts_by_hour = user.sent_shoutouts.filter(**base_query_kwargs).annotate(
        hour=ExtractHour('created_at')
    ).values('hour').annotate(count=Count('id'))
    
    for item in shoutouts_by_hour:
        hour_stats[item['hour']]['sent'] = item['count']
    
    # Get received shoutouts by hour
    received_by_hour = ShoutOutRecipient.objects.filter(
        recipient=user,
        **received_query_kwargs
    ).annotate(
        hour=ExtractHour('shoutout__created_at')
    ).values('hour').annotate(count=Count('id'))
    
    for item in received_by_hour:
        hour_stats[item['hour']]['received'] = item['count']
    
    # Get reactions by hour
    reactions_by_hour = Reaction.objects.filter(
        user=user,
        **base_query_kwargs
    ).annotate(
        hour=ExtractHour('created_at')
    ).values('hour').annotate(count=Count('id'))
    
    for item in reactions_by_hour:
        hour_stats[item['hour']]['reactions'] = item['count']
    
    # Convert to list sorted by hour
    hourly_data = []
    for hour in range(24):
        data = hour_stats[hour]
        hourly_data.append({
            'hour': f"{hour:02d}:00",
            'sent': data['sent'],
            'received': data['received'],
            'reactions': data['reactions'],
            'total': data['sent'] + data['received'] + data['reactions']
        })
    
    # 7. ACHIEVEMENT PROGRESS
    achievements = get_user_achievements(user)
    unlocked_count = sum(1 for a in achievements if a['unlocked'])
    total_achievements = len(achievements)
    
    # Calculate progress percentage for circular chart
    progress_percentage = (unlocked_count / total_achievements * 100) if total_achievements > 0 else 0
    
    # 8. ENGAGEMENT SCORE (weighted calculation)
    engagement_score = (
        user_stats['shoutouts_sent'] * 0.3 +
        user_stats['reactions_given'] * 0.2 +
        user_stats['comments_made'] * 0.2 +
        user_stats['shoutouts_received'] * 0.15 +
        user_stats['reactions_received'] * 0.15
    )
    
    # Normalize score to 0-100
    max_possible_score = 1000  # Adjust based on your scale
    normalized_score = min(100, (engagement_score / max_possible_score) * 100) if max_possible_score > 0 else 0
    
    # 9. RECENT ACTIVITY TIMELINE
    recent_activity = []
    
    # Get recent shoutouts sent
    recent_shoutouts = user.sent_shoutouts.order_by('-created_at')[:5]
    for shoutout in recent_shoutouts:
        recent_activity.append({
            'type': 'shoutout_sent',
            'title': f'Sent a shoutout to {shoutout.recipients.count()} people',
            'description': f'"{shoutout.message[:50]}..."',
            'time': shoutout.created_at,
            'icon': 'fas fa-bullhorn'
        })
    
    # Get recent shoutouts received
    recent_received = ShoutOutRecipient.objects.filter(
        recipient=user
    ).order_by('-shoutout__created_at')[:5]
    
    for recipient in recent_received:
        recent_activity.append({
            'type': 'shoutout_received',
            'title': f'Received shoutout from {recipient.shoutout.sender.username}',
            'description': f'"{recipient.shoutout.message[:50]}..."',
            'time': recipient.shoutout.created_at,
            'icon': 'fas fa-gift'
        })
    
    # Get recent reactions given
    recent_reactions = Reaction.objects.filter(
        user=user
    ).order_by('-created_at')[:5]
    
    for reaction in recent_reactions:
        recent_activity.append({
            'type': 'reaction_given',
            'title': f'Reacted {reaction.emoji} to {reaction.shoutout.sender.username}\'s shoutout',
            'description': f'"{reaction.shoutout.message[:50]}..."',
            'time': reaction.created_at,
            'icon': 'fas fa-hands-clapping'
        })
    
    # Sort all activity by time
    recent_activity.sort(key=lambda x: x['time'], reverse=True)
    
    # Convert to format for template
    timeline_items = recent_activity[:8]  # Take top 8 most recent
    
    # Prepare data for charts (convert to JSON for JavaScript)
    daily_activity_json = json.dumps(daily_activity)
    weekly_trends_json = json.dumps(weekly_trends)
    hourly_data_json = json.dumps(hourly_data)
    reaction_stats_json = json.dumps(all_reactions)
    
    context = {
        'user_stats': user_stats,
        'daily_activity': daily_activity,
        'daily_activity_json': daily_activity_json,
        'top_recipients': top_recipients,
        'top_reactors': top_reactors,
        'reaction_stats': all_reactions,
        'reaction_stats_json': reaction_stats_json,
        'weekly_trends': weekly_trends,
        'weekly_trends_json': weekly_trends_json,
        'hourly_data': hourly_data,
        'hourly_data_json': hourly_data_json,
        'achievements': achievements,
        'unlocked_count': unlocked_count,
        'total_achievements': total_achievements,
        'progress_percentage': progress_percentage,
        'engagement_score': round(normalized_score, 1),
        'timeline_items': timeline_items,
        'today': today,
        'week_ago': week_ago,
        'month_ago': month_ago,
        'time_filter': time_filter,
    }
    
    return render(request, 'shoutouts/analytics.html', context)
# views.py
#settings
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from .forms import UserProfileForm
from .models import User
# views.py
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
import json

# views.py (add these views)
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.conf import settings as django_settings
import json
from .forms import (
    UserProfileForm, ThemeForm, NotificationSettingsForm,
    LanguageForm, PrivacySettingsForm, SecurityForm, PasswordChangeForm
)

@login_required
def settings_page(request):
    """Main settings page"""
    return render(request,'shoutouts/settings/settings.html')

@login_required
def profile_settings(request):
    """Profile settings"""
    if request.method == 'POST':
        form = UserProfileForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, '✅ Profile updated successfully!')
            return redirect('profile_settings')
    else:
        form = UserProfileForm(instance=request.user)
    
    context = {
        'form': form,
        'active_tab': 'profile'
    }
    return render(request,'shoutouts/settings/profile.html', context)
# views.py - Update theme_settings view
@login_required
def theme_settings(request):
    """Theme and appearance settings"""
    # Get current theme settings from session or default
    theme_data = request.session.get('theme_settings', {})
    
    if request.method == 'POST':
        form = ThemeForm(request.POST, initial=theme_data)
        if form.is_valid():
            # Save to session
            request.session['theme_settings'] = form.cleaned_data
            request.session.modified = True
            
            # Apply theme immediately
            messages.success(request, '🎨 Theme settings applied!')
            
            # Redirect back to theme settings or dashboard
            if request.GET.get('redirect') == 'dashboard':
                return redirect('dashboard')
            return redirect('theme_settings')
    else:
        form = ThemeForm(initial=theme_data)
    
    context = {
        'form': form,
        'active_tab': 'theme',
        'current_theme': theme_data.get('theme', 'light'),
        'current_color_scheme': theme_data.get('color_scheme', 'default'),
    }
    return render(request, 'shoutouts/settings/theme.html', context)

@login_required
def notification_settings(request):
    """Notification settings"""
    notification_data = request.session.get('notification_settings', {})
    
    if request.method == 'POST':
        form = NotificationSettingsForm(request.POST, initial=notification_data)
        if form.is_valid():
            request.session['notification_settings'] = form.cleaned_data
            request.session.modified = True
            messages.success(request, '🔔 Notification settings saved!')
            return redirect('notification_settings')
    else:
        form = NotificationSettingsForm(initial=notification_data)
    
    context = {
        'form': form,
        'active_tab': 'notifications'
    }
    return render(request, 'shoutouts/settings/notifications.html', context)

@login_required
def language_settings(request):
    """Language and region settings"""
    language_data = request.session.get('language_settings', {})
    
    if request.method == 'POST':
        form = LanguageForm(request.POST, initial=language_data)
        if form.is_valid():
            request.session['language_settings'] = form.cleaned_data
            request.session.modified = True
            
            # Set language in session
            request.session['django_language'] = form.cleaned_data['language']
            
            messages.success(request, '🌍 Language settings saved!')
            return redirect('language_settings')
    else:
        form = LanguageForm(initial=language_data)
    
    context = {
        'form': form,
        'active_tab': 'language'
    }
    return render(request, 'shoutouts/settings/language.html', context)

@login_required
def privacy_settings(request):
    """Privacy settings"""
    privacy_data = request.session.get('privacy_settings', {})
    
    if request.method == 'POST':
        form = PrivacySettingsForm(request.POST, initial=privacy_data)
        if form.is_valid():
            request.session['privacy_settings'] = form.cleaned_data
            request.session.modified = True
            messages.success(request, '🔒 Privacy settings saved!')
            return redirect('privacy_settings')
    else:
        form = PrivacySettingsForm(initial=privacy_data)
    
    context = {
        'form': form,
        'active_tab': 'privacy'
    }
    return render(request, 'shoutouts/settings/privacy.html', context)

@login_required
def security_settings(request):
    """Security settings"""
    security_data = request.session.get('security_settings', {})
    
    if request.method == 'POST':
        form = SecurityForm(request.POST, initial=security_data)
        if form.is_valid():
            request.session['security_settings'] = form.cleaned_data
            request.session.modified = True
            messages.success(request, '🛡️ Security settings saved!')
            return redirect('security_settings')
    else:
        form = SecurityForm(initial=security_data)
    
    context = {
        'form': form,
        'active_tab': 'security'
    }
    return render(request, 'shoutouts/settings/security.html', context)

@login_required
def change_password(request):
    """Change password"""
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)  # Keep user logged in
            messages.success(request, '🔑 Password changed successfully!')
            return redirect('security_settings')
    else:
        form = PasswordChangeForm(request.user)
    
    context = {
        'form': form,
        'active_tab': 'security'
    }
    return render(request, 'shoutouts/settings/change_password.html', context)

@login_required
def account_settings(request):
    """Account settings"""
    if request.method == 'POST':
        if 'delete_account' in request.POST:
            # Handle account deletion
            if request.POST.get('confirm_delete') == 'DELETE':
                user = request.user
                user.delete()
                messages.success(request, '👋 Your account has been deleted.')
                return redirect('login')
            else:
                messages.error(request, 'Please type DELETE to confirm.')
    
    context = {
        'active_tab': 'account'
    }
    return render(request, 'shoutouts/settings/account.html', context)
# shoutouts/views.py - Update the create_report view
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from .models import ShoutOut, Report

@login_required
def create_report(request):
    if request.method == 'POST':
        shoutout_id = request.POST.get('shoutout_id')
        reason = request.POST.get('reason')
        details = request.POST.get('details', '')
        
        try:
            shoutout = get_object_or_404(ShoutOut, id=shoutout_id)
            
            # Don't allow users to report their own shoutouts
            if request.user == shoutout.sender:
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({
                        'success': False,
                        'error': 'You cannot report your own shoutout.'
                    })
                messages.error(request, "You cannot report your own shoutout.")
                return redirect(request.META.get('HTTP_REFERER', 'home'))
            
            # Check if user already reported this shoutout
            existing_report = Report.objects.filter(
                shoutout=shoutout,
                reported_by=request.user
            ).exists()
            
            if existing_report:
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({
                        'success': False,
                        'error': 'You have already reported this shoutout.'
                    })
                messages.warning(request, "You have already reported this shoutout.")
                return redirect(request.META.get('HTTP_REFERER', 'home'))
            
            # Create the report
            Report.objects.create(
                shoutout=shoutout,
                reported_by=request.user,
                reason=reason,
                details=details,
                status='pending'
            )
            
            # Check if it's an AJAX request
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': True,
                    'message': 'Report submitted successfully. Our moderators will review it.'
                })
            else:
                # For non-AJAX requests
                messages.success(request, "Thank you for your report. Our moderators will review it.")
                return redirect(request.META.get('HTTP_REFERER', 'home'))
                
        except Exception as e:
            print(f"Report error: {e}")  # Debug logging
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': False,
                    'error': 'An error occurred while submitting the report.'
                })
            messages.error(request, "An error occurred while submitting the report.")
            return redirect(request.META.get('HTTP_REFERER', 'home'))
    
    # If not a POST request
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'success': False,
            'error': 'Invalid request method.'
        })
    return redirect('home')
def notify_admins_manually(report):
    """Manually notify all admins about new report"""
    try:
        from .models import User, Notification
        
        # Get all admins
        admins = User.objects.filter(role='admin', is_active=True)
        
        for admin in admins:
            # Don't notify if admin reported their own content
            if admin != report.reported_by:
                Notification.objects.create(
                    user=admin,
                    sender=report.reported_by,
                    notification_type='report',
                    message=f"🚨 New Report #{report.id} - {report.get_reason_display()}",
                    shoutout=report.shoutout
                )
        
        print(f"[MANUAL] Notified {admins.count()} admins about report #{report.id}")
        return True
    except Exception as e:
        print(f"[MANUAL] Error notifying admins: {e}")
        return False
# In shoutouts/views.py - Update the my_reports view
from .models import User, ShoutOut, Report, AdminLog  # Make sure AdminLog is imported

@login_required
def my_reports(request):
    """Show user's own reports"""
    # Import AdminLog here if not imported at top
    from .models import AdminLog
    
    reports = Report.objects.filter(
        reported_by=request.user
    ).select_related('shoutout', 'reviewed_by').order_by('-created_at')
    
    # Get admin actions on user's reports
    report_ids = reports.values_list('id', flat=True)
    report_actions = AdminLog.objects.filter(
        target_type='report',
        target_id__in=report_ids
    ).select_related('admin')
    
    # Organize actions by report
    actions_by_report = {}
    for action in report_actions:
        if action.target_id not in actions_by_report:
            actions_by_report[action.target_id] = []
        actions_by_report[action.target_id].append(action)
    
    context = {
        'reports': reports,
        'actions_by_report': actions_by_report,
        'total_reports': reports.count(),
        'pending_reports': reports.filter(status='pending').count(),
        'resolved_reports': reports.filter(status='resolved').count(),
    }
    
    return render(request,'shoutouts/my_reports.html', context)
# shoutouts/views.py
# views.py
from django.http import JsonResponse
import json
# views.py - Add these functions
from django.http import JsonResponse
import json

@login_required
def quick_change_theme(request):
    """Quick theme change from dropdown"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            theme = data.get('theme')
            
            # Validate theme
            valid_themes = ['light', 'dark', 'auto']
            if theme not in valid_themes:
                return JsonResponse({'success': False, 'error': 'Invalid theme'})
            
            # Save to session AND user profile
            request.session['theme'] = theme
            
            # Also save to user model if you have theme field
            # Example: request.user.theme = theme
            # request.user.save()
            
            return JsonResponse({'success': True})
            
        except json.JSONDecodeError:
            return JsonResponse({'success': False, 'error': 'Invalid JSON'})
    
    return JsonResponse({'success': False, 'error': 'Invalid request method'})

# Add middleware to apply theme to all views
class ThemeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        # Get theme from session
        theme = request.session.get('theme', 'light')
        
        # Add theme to template context
        request.theme = theme
        
        response = self.get_response(request)
        return response
    # Add these imports at the top
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.contrib.auth.decorators import login_required
from accounts.models import User
from .models import ShoutOut, ShoutOutRecipient, Reaction, Comment, CommentLike, Report
import json
@login_required
def shoutout_detail_api(request, shoutout_id):
    """API endpoint for shoutout details - FIXED WITH CORRECT FIELD NAME"""
    shoutout = get_object_or_404(ShoutOut, id=shoutout_id)
    
    # Get reaction counts - FIXED: use emoji field instead of reaction_type
    likes_count = Reaction.objects.filter(shoutout=shoutout, emoji='👍').count()
    hearts_count = Reaction.objects.filter(shoutout=shoutout, emoji='❤️').count()
    party_count = Reaction.objects.filter(shoutout=shoutout, emoji='🎉').count()
    claps_count = Reaction.objects.filter(shoutout=shoutout, emoji='👏').count()
    
    # Check if current user has reacted - FIXED: use emoji field
    user_liked = Reaction.objects.filter(shoutout=shoutout, user=request.user, emoji='👍').exists()
    user_hearted = Reaction.objects.filter(shoutout=shoutout, user=request.user, emoji='❤️').exists()
    user_party = Reaction.objects.filter(shoutout=shoutout, user=request.user, emoji='🎉').exists()
    user_clapped = Reaction.objects.filter(shoutout=shoutout, user=request.user, emoji='👏').exists()
    
    # Get recipients
    recipients = []
    for recipient in shoutout.recipients.all():
        recipients.append({
            'id': recipient.id,
            'username': recipient.username,
            'avatar_url': recipient.profile_image.url if hasattr(recipient, 'profile_image') and recipient.profile_image else None,
        })
    
    data = {
        'ok': True,
        'id': shoutout.id,
        'message': shoutout.message,
        'image_url': shoutout.image.url if shoutout.image else None,
        'likes': likes_count,
        'hearts': hearts_count,
        'party': party_count,
        'claps': claps_count,
        'comments_count': shoutout.comments.count(),
        'created_at': shoutout.created_at.isoformat(),
        'sender_username': shoutout.sender.username,
        'sender_avatar': shoutout.sender.profile_image.url if hasattr(shoutout.sender, 'profile_image') and shoutout.sender.profile_image else None,
        'recipients': recipients,
        'user_reactions': {
            'liked': user_liked,
            'hearted': user_hearted,
            'partied': user_party,
            'clapped': user_clapped
        }
    }
    
    return JsonResponse(data)

@login_required
def toggle_reaction_api(request, shoutout_id):
    """Toggle reaction for a shoutout - FIXED WITH CORRECT FIELD NAME"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            emoji = data.get('emoji')
            
            shoutout = get_object_or_404(ShoutOut, id=shoutout_id)
            
            # Check if user already reacted with this emoji
            reaction = Reaction.objects.filter(
                shoutout=shoutout,
                user=request.user,
                emoji=emoji  # FIXED: use emoji field
            ).first()
            
            if reaction:
                # Remove reaction
                reaction.delete()
                action = "removed"
            else:
                # Add reaction
                Reaction.objects.create(
                    shoutout=shoutout,
                    user=request.user,
                    emoji=emoji  # FIXED: use emoji field
                )
                action = "added"
            
            # Get updated counts - FIXED: use emoji field
            likes_count = Reaction.objects.filter(shoutout=shoutout, emoji='👍').count()
            hearts_count = Reaction.objects.filter(shoutout=shoutout, emoji='❤️').count()
            party_count = Reaction.objects.filter(shoutout=shoutout, emoji='🎉').count()
            claps_count = Reaction.objects.filter(shoutout=shoutout, emoji='👏').count()
            
            return JsonResponse({
                'ok': True,
                'action': action,
                'counts': {
                    '👍': likes_count,
                    '❤️': hearts_count,
                    '🎉': party_count,
                    '👏': claps_count
                }
            })
            
        except Exception as e:
            return JsonResponse({'ok': False, 'error': str(e)})
    
    return JsonResponse({'ok': False, 'error': 'Invalid method'})

@login_required
def get_reactors_api(request, shoutout_id, emoji):
    """Get list of users who reacted with specific emoji - FIXED WITH CORRECT FIELD NAME"""
    shoutout = get_object_or_404(ShoutOut, id=shoutout_id)
    
    reactors = Reaction.objects.filter(
        shoutout=shoutout,
        emoji=emoji  # FIXED: use emoji field
    ).select_related('user')
    
    users = []
    for reactor in reactors:
        users.append({
            'id': reactor.user.id,
            'username': reactor.user.username,
            'avatar': reactor.user.profile_image.url if hasattr(reactor.user, 'profile_image') and reactor.user.profile_image else None
        })
    
    return JsonResponse({'ok': True, 'users': users})

# Also update any other views that use reaction_type
@login_required
def user_posts_api(request, user_id):
    """API endpoint for user's posts - FIXED"""
    user = get_object_or_404(User, id=user_id)
    posts = ShoutOut.objects.filter(sender=user).order_by('-created_at')[:12]
    
    posts_data = []
    for post in posts:
        # Count reactions - FIXED: use emoji field
        hearts_count = Reaction.objects.filter(shoutout=post, emoji='❤️').count()
        
        posts_data.append({
            'id': post.id,
            'message_preview': post.message[:100] + ('...' if len(post.message) > 100 else ''),
            'image_url': post.image.url if post.image else None,
            'hearts_count': hearts_count or getattr(post, 'hearts', 0),
            'comments_count': post.comments.count(),
            'created_at': post.created_at.isoformat(),
        })
    
    return JsonResponse({'ok': True, 'posts': posts_data})

@login_required
def user_received_api(request, user_id):
    """API endpoint for shoutouts received by user - FIXED"""
    user = get_object_or_404(User, id=user_id)
    
    received = ShoutOut.objects.filter(recipients=user).order_by('-created_at')[:12]
    
    received_data = []
    for shoutout in received:
        # Count reactions - FIXED: use emoji field
        hearts_count = Reaction.objects.filter(shoutout=shoutout, emoji='❤️').count()
        
        received_data.append({
            'id': shoutout.id,
            'message_preview': shoutout.message[:100] + ('...' if len(shoutout.message) > 100 else ''),
            'image_url': shoutout.image.url if shoutout.image else None,
            'sender_name': shoutout.sender.username,
            'hearts_count': hearts_count or getattr(shoutout, 'hearts', 0),
            'comments_count': shoutout.comments.count(),
            'created_at': shoutout.created_at.isoformat(),
        })
    
    return JsonResponse({'ok': True, 'received': received_data})

# If you have Instagram API endpoints, update them too:
@login_required
def instagram_profile_api(request, user_id): 
    """API endpoint for Instagram-style profile"""
    user = get_object_or_404(User, id=user_id)
    
    # Get user stats
    posts_count = ShoutOut.objects.filter(sender=user).count()
    received_count = ShoutOut.objects.filter(recipients=user).count()
    
    data = {
        'ok': True,
        'user_id': user.id,
        'username': user.username,
        'full_name': user.get_full_name() or user.username,
        'avatar_url': user.profile_image.url if hasattr(user, 'profile_image') and user.profile_image else None,
        'bio': getattr(user.profile, 'bio', None) if hasattr(user, 'profile') else None,
        'website': getattr(user.profile, 'website', None) if hasattr(user, 'profile') else None,
        'posts_count': posts_count,
        'received_count': received_count,
        'following_count': 0,  # Placeholder if you don't have following system
        'followers_count': 0,  # Placeholder if you don't have followers system
    }
    
    return JsonResponse(data)

# Also update the all_user_posts_api and all_user_received_api if they exist
@login_required
def all_user_posts_api(request, user_id):
    """API endpoint for ALL user posts (for infinite scroll) - FIXED"""
    user = get_object_or_404(User, id=user_id)
    offset = int(request.GET.get('offset', 0))
    limit = int(request.GET.get('limit', 12))
    
    posts = ShoutOut.objects.filter(sender=user).order_by('-created_at')[offset:offset+limit]
    
    posts_data = []
    for post in posts:
        # Count reactions - FIXED: use emoji field
        hearts_count = Reaction.objects.filter(shoutout=post, emoji='❤️').count()
        
        posts_data.append({
            'id': post.id,
            'message_preview': post.message[:100] + ('...' if len(post.message) > 100 else ''),
            'image_url': post.image.url if post.image else None,
            'hearts_count': hearts_count or getattr(post, 'hearts', 0),
            'comments_count': post.comments.count(),
            'created_at': post.created_at.isoformat(),
        })
    
    has_more = ShoutOut.objects.filter(sender=user).count() > offset + limit
    
    return JsonResponse({'ok': True, 'posts': posts_data, 'has_more': has_more})

@login_required
def all_user_received_api(request, user_id):
    """API endpoint for ALL received shoutouts (for infinite scroll) - FIXED"""
    user = get_object_or_404(User, id=user_id)
    offset = int(request.GET.get('offset', 0))
    limit = int(request.GET.get('limit', 12))
    
    received = ShoutOut.objects.filter(recipients=user).order_by('_created_at')[offset:offset+limit]
    
    received_data = []
    for shoutout in received:
        # Count reactions - FIXED: use emoji field
        hearts_count = Reaction.objects.filter(shoutout=shoutout, emoji='❤️').count()
        
        received_data.append({
            'id': shoutout.id,
            'message_preview': shoutout.message[:100] + ('...' if len(shoutout.message) > 100 else ''),
            'image_url': shoutout.image.url if shoutout.image else None,
            'sender_name': shoutout.sender.username,
            'hearts_count': hearts_count or getattr(shoutout, 'hearts', 0),
            'comments_count': shoutout.comments.count(),
            'created_at': shoutout.created_at.isoformat(),
        })
    
    has_more = ShoutOut.objects.filter(recipients=user).count() > offset + limit
    
    return JsonResponse({'ok': True, 'received': received_data, 'has_more': has_more})

# Update the comment API views as well
@login_required
def add_comment_api(request, shoutout_id):
    """Add a comment to a shoutout"""
    if request.method == 'POST':
        text = request.POST.get('text', '').strip()
        parent_id = request.POST.get('parent_id')
        
        if not text:
            return JsonResponse({'ok': False, 'error': 'Comment cannot be empty'})
        
        shoutout = get_object_or_404(ShoutOut, id=shoutout_id)
        parent = None
        if parent_id:
            parent = get_object_or_404(Comment, id=parent_id)
        
        comment = Comment.objects.create(
            shoutout=shoutout,
            user=request.user,
            text=text,
            parent=parent
        )
        
        # Return success response
        return JsonResponse({
            'ok': True,
            'comment_id': comment.id,
            'message': 'Comment added successfully'
        })
    
    return JsonResponse({'ok': False, 'error': 'Invalid method'})

# Add this helper function for comment likes
@login_required
def toggle_comment_like_api(request, comment_id):
    """Toggle like for a comment"""
    if request.method == 'POST':
        try:
            comment = get_object_or_404(Comment, id=comment_id)
            
            # Check if user already liked this comment
            like = CommentLike.objects.filter(
                comment=comment,
                user=request.user
            ).first()
            
            if like:
                # Remove like
                like.delete()
                liked = False
            else:
                # Add like
                CommentLike.objects.create(
                    comment=comment,
                    user=request.user
                )
                liked = True
            
            # Get updated like count
            likes_count = comment.likes.count()
            
            return JsonResponse({
                'ok': True,
                'liked': liked,
                'likes_count': likes_count
            })
            
        except Exception as e:
            return JsonResponse({'ok': False, 'error': str(e)})
    
    return JsonResponse({'ok': False, 'error': 'Invalid method'})
# In shoutouts/views.py
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
import json
import uuid
from datetime import datetime
from django.utils import timezone
from .models import User, CallLog

@csrf_exempt
@login_required
def start_call(request, user_id):
    """
    Start a voice or video call
    """
    print(f"Start call request from {request.user.id} to {user_id}")
    
    if request.method != 'POST':
        return JsonResponse({
            'success': False,
            'error': 'Only POST method allowed'
        }, status=405)
    
    
    try:
        # Get recipient
        recipient = User.objects.get(id=user_id)
        
        # Check if recipient is the same as caller
        if recipient.id == request.user.id:
            return JsonResponse({
                'success': False,
                'error': 'Cannot call yourself'
            }, status=400)
        
        # Get call type from request
        call_type = request.POST.get('call_type', 'voice')
        if call_type not in ['voice', 'video']:
            call_type = 'voice'
        
        # Check if there's already an active call
        active_call = CallLog.objects.filter(
            caller=request.user,
            receiver=recipient,
            ended_at__isnull=True
        ).first()
        
        if active_call:
            return JsonResponse({
                'success': False,
                'error': 'You already have an active call with this user'
            }, status=400)
        
        # Create call log entry
        call_log = CallLog.objects.create(
            caller=request.user,
            receiver=recipient,
            call_type=call_type,
            status='missed',  # Default status, will update when answered
            started_at=timezone.now()
        )
        
        
        
        # Prepare response data
        call_data = {
            'call_id': str(call_log.id),
            'call_type': call_type,
            'caller': {
                'id': request.user.id,
                'username': request.user.username,
                'avatar': request.user.profile_image.url if request.user.profile_image else None
            },
            'receiver': {
                'id': recipient.id,
                'username': recipient.username,
                'avatar': recipient.profile_image.url if recipient.profile_image else None
            },
            'status': 'initiated',
            'started_at': call_log.started_at.isoformat(),
            'message': f'{call_type.capitalize()} call initiated'
        }
        
        
        
        return JsonResponse({
            'success': True,
            'call_id': str(call_log.id),
            'call': call_data
        })
        
    except User.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'User not found'
        }, status=404)
    except Exception as e:
        print(f"Error starting call: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'Server error: {str(e)}'
        }, status=500)
    

@csrf_exempt
@login_required
def answer_call(request, call_id):
    """
    Answer a call
    """
    print(f"Answer call request for {call_id}")
    
    if request.method != 'POST':
        return JsonResponse({
            'success': False,
            'error': 'Only POST method allowed'
        }, status=405)
    
    try:
        # Get call log
        call_log = CallLog.objects.get(id=call_id)
        
        # Check if user is the receiver
        if call_log.receiver != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not the receiver of this call'
            }, status=403)
        
        # Update call status
        call_log.status = 'answered'
        call_log.save()
        
        return JsonResponse({
            'success': True,
            'message': 'Call answered successfully',
            'call': {
                'call_id': str(call_log.id),
                'status': 'answered',
                'answered_at': timezone.now().isoformat()
            }
        })
        
    except CallLog.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Call not found'
        }, status=404)
    except Exception as e:
        print(f"Error answering call: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'Server error: {str(e)}'
        }, status=500)

@csrf_exempt
@login_required
def end_call(request, call_id):
    """
    End a call
    """
    print(f"End call request for {call_id}")
    
    if request.method != 'POST':
        return JsonResponse({
            'success': False,
            'error': 'Only POST method allowed'
        }, status=405)
    
    try:
        # Get call log
        call_log = CallLog.objects.get(id=call_id)
        
        # Check if user is part of the call
        if call_log.caller != request.user and call_log.receiver != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not part of this call'
            }, status=403)
        
        # Calculate duration if call was answered
        duration = 0
        if call_log.status == 'answered':
            ended_at = timezone.now()
            duration = int((ended_at - call_log.started_at).total_seconds())
            call_log.duration = duration
            call_log.ended_at = ended_at
        else:
            call_log.ended_at = timezone.now()
        
        call_log.save()
        
        return JsonResponse({
            'success': True,
            'message': 'Call ended successfully',
            'call': {
                'call_id': str(call_log.id),
                'status': 'ended',
                'ended_at': call_log.ended_at.isoformat(),
                'duration': duration
            }
        })
        
    except CallLog.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Call not found'
        }, status=404)
    except Exception as e:
        print(f"Error ending call: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'Server error: {str(e)}'
        }, status=500)

@csrf_exempt
@login_required
def call_status(request, call_id):
    """
    Get call status
    """
    try:
        call_log = CallLog.objects.get(id=call_id)
        
        # Check if user is part of the call
        if call_log.caller != request.user and call_log.receiver != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not part of this call'
            }, status=403)
        
        return JsonResponse({
            'success': True,
            'call': {
                'call_id': str(call_log.id),
                'status': call_log.status,
                'call_type': call_log.call_type,
                'duration': call_log.duration,
                'started_at': call_log.started_at.isoformat() if call_log.started_at else None,
                'ended_at': call_log.ended_at.isoformat() if call_log.ended_at else None
            }
        })
        
    except CallLog.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Call not found'
        }, status=404)
    except Exception as e:
        print(f"Error getting call status: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'Server error: {str(e)}'
        }, status=500)

@csrf_exempt
@login_required
def reject_call(request, call_id):
    """
    Reject a call
    """
    try:
        call_log = CallLog.objects.get(id=call_id)
        
        # Check if user is the receiver
        if call_log.receiver != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not the receiver of this call'
            }, status=403)
        
        # Update call status
        call_log.status = 'rejected'
        call_log.ended_at = timezone.now()
        call_log.save()
        
        return JsonResponse({
            'success': True,
            'message': 'Call rejected',
            'call': {
                'call_id': str(call_log.id),
                'status': 'rejected',
                'ended_at': call_log.ended_at.isoformat()
            }
        })
        
    except CallLog.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Call not found'
        }, status=404)
    except Exception as e:
        print(f"Error rejecting call: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'Server error: {str(e)}'
        }, status=500)
#Add this to your Django views.py
@csrf_exempt
@login_required
def incoming_calls(request):
    """
    Get incoming calls for the current user
    """
    try:
        # Get calls where user is receiver and status is initiated
        incoming_calls_list = CallLog.objects.filter(
            receiver=request.user,
            status='initiated',  # Or 'missed' depending on your logic
            ended_at__isnull=True
        ).order_by('-started_at')
        
        calls_data = []
        for call in incoming_calls_list:
            calls_data.append({
                'call_id': str(call.id),
                'call_type': call.call_type,
                'caller': {
                    'id': call.caller.id,
                    'username': call.caller.username,
                    'avatar': call.caller.profile_image.url if call.caller.profile_image else None
                },
                'status': call.status,
                'started_at': call.started_at.isoformat(),
                'is_missed': call.status == 'missed'
            })
        
        return JsonResponse({
            'success': True,
            'incoming_calls': calls_data
        })
        
    except Exception as e:
        print(f"Error getting incoming calls: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'Server error: {str(e)}'
        }, status=500)

#Add URL to urls.py
#this is separate the cll log
# In shoutouts/views.py
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
import json
import uuid
from datetime import datetime
from django.utils import timezone
from .models import User, CallLog

@login_required
def call_page(request, call_id=None, user_id=None):
    """
    Render the call page for voice/video calls
    """
    context = {}
    
    if call_id:
        # Existing call
        try:
            call = CallLog.objects.get(id=call_id)
            
            # Check if user is part of the call
            if call.caller != request.user and call.receiver != request.user:
                return redirect('messages')
            
            # Determine direction
            direction = 'outgoing' if call.caller == request.user else 'incoming'
            other_user = call.receiver if direction == 'outgoing' else call.caller
            
            context = {
                'call_id': str(call.id),
                'user_id': str(other_user.id),
                'call_type': call.call_type,
                'direction': direction,
                'caller_name': other_user.username,
                'caller_avatar': other_user.profile_image.url if other_user.profile_image else None
            }
            
        except CallLog.DoesNotExist:
            return redirect('messages')
            
    elif user_id:
        # New call
        try:
            recipient = User.objects.get(id=user_id)
            
            # Create new call log
            call_type = request.GET.get('type', 'voice')
            call = CallLog.objects.create(
                caller=request.user,
                receiver=recipient,
                call_type=call_type,
                status='initiated',
                started_at=timezone.now()
            )
            
            context = {
                'call_id': str(call.id),
                'user_id': str(recipient.id),
                'call_type': call_type,
                'direction': 'outgoing',
                'caller_name': recipient.username,
                'caller_avatar': recipient.profile_image.url if recipient.profile_image else None
            }
            
        except User.DoesNotExist:
            return redirect('messages')
    
    else:
        return redirect('messages')
    
    return render(request, 'shoutouts/coll_log/call_page.html', context)

# Add WebSocket consumer for real-time calls
# Create a new file: shoutouts/consumers.py

    

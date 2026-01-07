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

            for recipient in form.cleaned_data["recipients"]:
                ShoutOutRecipient.objects.create(shoutout=shoutout, recipient=recipient)

            messages.success(request, "Shout-out posted successfully!")
            return redirect("dashboard")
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

@login_required
def dashboard(request):
    shoutouts = ShoutOut.objects.prefetch_related("reactions", "comments", "recipients").select_related("sender")
    user = request.user
    sender = request.GET.get("sender")
    department = request.GET.get("department")
    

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

        sent = ShoutOut.objects.filter(sender=user, created_at__range=(start, end)).count()
        received = ShoutOutRecipient.objects.filter(
            recipient=user,
            shoutout__created_at__range=(start, end)
        ).count()

        weekly_activity.append({
            "date": date.strftime("%a"),
            "full_date": date.strftime("%Y-%m-%d"),
            "shoutouts_sent": sent,
            "shoutouts_received": received,
            "total": sent + received
        })

    # ===== 6. TOP PERFORMERS =====
    top_performers = User.objects.filter(is_active=True).annotate(
        total_shoutouts_sent=Count('sent_shoutouts'),
        total_shoutouts_received=Count('shoutoutrecipient'),
        total_reactions=Count('sent_shoutouts__reactions'),
        total_comments=Count('sent_shoutouts__comments'),
        total_activity=ExpressionWrapper(
            Count('sent_shoutouts') +
            Count('shoutoutrecipient') +
            Count('sent_shoutouts__reactions') +
            Count('sent_shoutouts__comments'),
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
@login_required
def user_profile(request, user_id):
    user = get_object_or_404(User, id=user_id)
    
    # ALWAYS works for sent
    sent_shoutouts = ShoutOut.objects.filter(sender=user).count()
    recent_shoutouts_sent = ShoutOut.objects.filter(sender=user).order_by('-created_at')[:5]
    
    # For received, try multiple approaches
    received_shoutouts = 0
    recent_shoutouts_received = []
    
    try:
        # Try through model approach
        received_shoutouts = ShoutOut.objects.filter(
            shoutoutrecipient__recipient=user
        ).count()
        
        recent_shoutouts_received = ShoutOut.objects.filter(
            shoutoutrecipient__recipient=user
        ).order_by('-created_at').distinct()[:5]
        
    except Exception as e1:
        try:
            # Try direct ManyToMany
            received_shoutouts = ShoutOut.objects.filter(recipients=user).count()
            recent_shoutouts_received = ShoutOut.objects.filter(
                recipients=user
            ).order_by('-created_at').distinct()[:5]
            
        except Exception as e2:
            try:
                # Try __in lookup
                received_shoutouts = ShoutOut.objects.filter(recipients__in=[user]).count()
                recent_shoutouts_received = ShoutOut.objects.filter(
                    recipients__in=[user]
                ).order_by('-created_at').distinct()[:5]
                
            except Exception as e3:
                # Last resort - count through related name if it exists
                if hasattr(user, 'received_shoutouts'):
                    received_shoutouts = user.received_shoutouts.count()
                    recent_shoutouts_received = user.received_shoutouts.order_by('-created_at')[:5]
    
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
#notification my dear one 
# views.py
# views.py
# shoutouts/views.py - CLEAN VERSION
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.db.models import Q
import json
from django.utils import timezone

# Import your models
from .models import (
    ShoutOut, ShoutOutRecipient, Reaction, Comment,
    Notification, PrivateMessage, MessageThread
)

# ========== NOTIFICATION VIEWS ==========
@login_required
def notifications_page(request):
    """Main notifications page"""
    notifications = Notification.objects.filter(user=request.user)[:50]
    unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
    
    context = {
        'notifications': notifications,
        'unread_count': unread_count,
        'page_title': 'Notifications',
    }
    return render(request, 'shoutouts/notifications.html', context)

@login_required
def mark_notification_read(request, notification_id):
    """Mark a notification as read"""
    notification = get_object_or_404(Notification, id=notification_id, user=request.user)
    notification.is_read = True
    notification.save()
    return JsonResponse({'success': True})

@login_required
def mark_all_notifications_read(request):
    """Mark all notifications as read"""
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return JsonResponse({'success': True})

@login_required
def delete_notification(request, notification_id):
    """Delete a notification"""
    notification = get_object_or_404(Notification, id=notification_id, user=request.user)
    notification.delete()
    return JsonResponse({'success': True})

@login_required
def clear_all_notifications(request):
    """Clear all notifications"""
    Notification.objects.filter(user=request.user).delete()
    return JsonResponse({'success': True})

@login_required
def get_unread_count(request):
    """Get unread notification count (for AJAX)"""
    count = Notification.objects.filter(user=request.user, is_read=False).count()
    return JsonResponse({'count': count})

@login_required
def get_recent_notifications(request):
    """Get recent notifications (for dropdown)"""
    notifications = Notification.objects.filter(user=request.user)[:10]
    data = []
    for notif in notifications:
        data.append({
            'id': notif.id,
            'type': notif.notification_type,
            'title': notif.title,
            'message': notif.message,
            'is_read': notif.is_read,
            'created_at': notif.created_at.strftime('%H:%M'),
            'time_ago': get_time_ago(notif.created_at),
        })
    return JsonResponse({'notifications': data})

# Helper function for time ago
def get_time_ago(dt):
    """Return human-readable time ago string"""
    now = timezone.now()
    diff = now - dt
    
    if diff.days > 365:
        years = diff.days // 365
        return f"{years}y ago"
    elif diff.days > 30:
        months = diff.days // 30
        return f"{months}mo ago"
    elif diff.days > 0:
        return f"{diff.days}d ago"
    elif diff.seconds > 3600:
        hours = diff.seconds // 3600
        return f"{hours}h ago"
    elif diff.seconds > 60:
        minutes = diff.seconds // 60
        return f"{minutes}m ago"
    else:
        return "just now"

# ========== MESSAGING VIEWS ==========
@login_required
def messages_page(request):
    """Main messages page with threads"""
    threads = MessageThread.objects.filter(participants=request.user).prefetch_related('participants')
    
    # Add unread count for each thread
    for thread in threads:
        other_user = thread.get_other_user(request.user)
        if other_user:
            thread.unread_count = PrivateMessage.objects.filter(
                sender=other_user,
                receiver=request.user,
                is_read=False
            ).count()
    
    context = {
        'threads': threads,
        'page_title': 'Messages',
    }
    return render(request, 'shoutouts/messages.html', context)

@login_required
def message_thread(request, user_id):
    """Individual message thread with a user"""
    from django.contrib.auth import get_user_model
    User = get_user_model()
    other_user = get_object_or_404(User, id=user_id)
    
    # Get or create thread
    thread = MessageThread.objects.filter(participants=request.user).filter(participants=other_user).first()
    if not thread:
        thread = MessageThread.objects.create()
        thread.participants.add(request.user, other_user)
        thread.save()
    
    # Get messages
    messages = PrivateMessage.objects.filter(
        Q(sender=request.user, receiver=other_user) | 
        Q(sender=other_user, receiver=request.user)
    ).order_by('created_at')[:100]
    
    # Mark messages as read
    PrivateMessage.objects.filter(receiver=request.user, sender=other_user, is_read=False).update(is_read=True)
    
    context = {
        'thread': thread,
        'other_user': other_user,
        'messages': messages,
        'page_title': f'Chat with @{other_user.username}',
    }
    return render(request, 'shoutouts/message_thread.html', context)

@login_required
def send_message(request, user_id):
    """Send a message to a user"""
    if request.method == 'POST':
        from django.contrib.auth import get_user_model
        User = get_user_model()
        other_user = get_object_or_404(User, id=user_id)
        message_text = request.POST.get('message', '').strip()
        
        if message_text:
            # Create message
            message = PrivateMessage.objects.create(
                sender=request.user,
                receiver=other_user,
                message=message_text
            )
            
            # Update thread
            thread = MessageThread.objects.filter(participants=request.user).filter(participants=other_user).first()
            if thread:
                thread.last_message = message
                thread.save()
            
            # Create notification for receiver
            Notification.objects.create(
                user=other_user,
                notification_type='message',
                title=f'New message from @{request.user.username}',
                message=message_text[:100],
                related_id=message.id
            )
            
            return JsonResponse({
                'success': True, 
                'message_id': message.id,
                'created_at': message.created_at.strftime('%H:%M')
            })
    
    return JsonResponse({'success': False, 'error': 'Invalid request'})

@login_required
def get_new_messages(request, thread_id, last_message_id):
    """Get new messages for a thread (for live updates)"""
    thread = get_object_or_404(MessageThread, id=thread_id, participants=request.user)
    
    # Get the other user in this thread
    other_user = thread.get_other_user(request.user)
    
    if not other_user:
        return JsonResponse({'messages': []})
    
    # Get messages after last_message_id between these two users
    messages = PrivateMessage.objects.filter(
        id__gt=last_message_id,
        sender__in=[request.user, other_user],
        receiver__in=[request.user, other_user]
    ).order_by('created_at')
    
    data = []
    for msg in messages:
        data.append({
            'id': msg.id,
            'sender_id': msg.sender.id,
            'sender_name': msg.sender.username,
            'message': msg.message,
            'created_at': msg.created_at.strftime('%H:%M'),
            'is_own': msg.sender == request.user,
        })
    
    return JsonResponse({'messages': data})

@login_required
def delete_message(request, message_id):
    """Delete a message"""
    message = get_object_or_404(PrivateMessage, id=message_id, sender=request.user)
    message.delete()
    return JsonResponse({'success': True})

@login_required
def delete_thread(request, thread_id):
    """Delete a message thread"""
    thread = get_object_or_404(MessageThread, id=thread_id, participants=request.user)
    
    # Delete all messages in this thread
    other_user = thread.get_other_user(request.user)
    if other_user:
        PrivateMessage.objects.filter(
            Q(sender=request.user, receiver=other_user) |
            Q(sender=other_user, receiver=request.user)
        ).delete()
    
    thread.delete()
    return JsonResponse({'success': True})

# ========== HELPER FUNCTIONS ==========
def create_reaction_notification(reaction):
    """Create notification when someone reacts to a shoutout"""
    Notification.objects.create(
        user=reaction.shoutout.sender,
        notification_type='reaction',
        title=f'@{reaction.user.username} reacted to your shoutout',
        message=f'Reacted with {reaction.emoji}',
        related_id=reaction.shoutout.id
    )

def create_shoutout_notification(shoutout, recipient):
    """Create notification when someone sends a shoutout"""
    Notification.objects.create(
        user=recipient,
        notification_type='shoutout',
        title=f'@{shoutout.sender.username} sent you a shoutout!',
        message=shoutout.message[:100],
        related_id=shoutout.id
    )

def create_comment_notification(comment):
    """Create notification when someone comments on a shoutout"""
    Notification.objects.create(
        user=comment.shoutout.sender,
        notification_type='comment',
        title=f'@{comment.user.username} commented on your shoutout',
        message=comment.text[:100],
        related_id=comment.shoutout.id
    )

# ========== DASHBOARD VIEW ==========
@login_required
def dashboard(request):
    """Dashboard view with notification count"""
    # ... your existing dashboard logic ...
    
    # Get unread notification count
    unread_count = Notification.objects.filter(
        user=request.user, 
        is_read=False
    ).count()
    
    context = {
        # ... your existing dashboard context ...
        'unread_notifications_count': unread_count,
    }
    
    return render(request, 'shoutouts/dashboard.html', context)
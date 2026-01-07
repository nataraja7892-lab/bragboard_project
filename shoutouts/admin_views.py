# shoutouts/admin_views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.http import JsonResponse, HttpResponse
from django.db.models import Count, Q, Sum, Avg, F, DurationField, ExpressionWrapper, DateTimeField
from django.db.models.functions import TruncDate, TruncMonth, ExtractHour
from django.utils import timezone
from datetime import timedelta, datetime
import json
from django.core.paginator import Paginator
from django.db import transaction
from django.contrib import messages
from decimal import Decimal
import csv

from .models import (
    User, ShoutOut, Reaction, Comment, 
    ShoutOutRecipient, Report, AdminLog, Notification,
    PrivateMessage, MessageLike, MessageReaction, CallLog
)
from .forms import AdminReportForm
from django.db.models import Count


# Check if user is admin
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.exceptions import PermissionDenied

def is_admin(user):
    """Check if user is admin (superuser OR has admin role)"""
    # First check if user is authenticated
    if not user.is_authenticated:
        return False
    
    # Check if superuser OR has admin role
    if user.is_superuser:
        return True
    
    # Check for admin role (using getattr in case role field doesn't exist)
    user_role = getattr(user, 'role', None)
    if user_role == "admin":
        return True
    
    return False

def admin_required(view_func):
    """Decorator that checks if user is admin/superuser"""
    
    def _wrapped_view(request, *args, **kwargs):
        # Check if user is authenticated
        if not request.user.is_authenticated:
            # Redirect to ADMIN login page (not regular login)
            from django.shortcuts import redirect
            from django.urls import reverse
            
            # Get the next parameter for redirect after login
            next_url = request.get_full_path()
            admin_login_url = reverse('admin_login') + f'?next={next_url}'
            return redirect(admin_login_url)
        
        # Check if user is admin/superuser
        if not is_admin(request.user):
            # User is logged in but not admin - show permission denied
            raise PermissionDenied("You don't have permission to access this page.")
        
        # User is admin, proceed to view
        return view_func(request, *args, **kwargs)
    
    return _wrapped_view

# Admin dashboard home
from django.db.models import Count
from django.db.models import Count, Subquery, OuterRef
@admin_required
def admin_dashboard(request):
    # Calculate metrics
    today = timezone.now().date()
    week_ago = today - timedelta(days=7)
    month_ago = today - timedelta(days=30)
    
    # User statistics
    total_users = User.objects.count()
    new_users_today = User.objects.filter(date_joined__date=today).count()
    new_users_week = User.objects.filter(date_joined__date__gte=week_ago).count()
    
    # Shoutout statistics
    total_shoutouts = ShoutOut.objects.count()
    shoutouts_today = ShoutOut.objects.filter(created_at__date=today).count()
    shoutouts_week = ShoutOut.objects.filter(created_at__date__gte=week_ago).count()
    
    # Engagement statistics
    total_reactions = Reaction.objects.count()
    total_comments = Comment.objects.count()
    avg_shoutouts_per_user = total_shoutouts / total_users if total_users > 0 else 0
    
    # Department statistics
    department_stats = User.objects.values('department').annotate(
        count=Count('id'),
        shoutouts=Count('sent_shoutouts')
    ).order_by('-count')
    
    # Recent activities
    recent_shoutouts = ShoutOut.objects.select_related('sender').prefetch_related('recipients').order_by('-created_at')[:10]
    recent_users = User.objects.order_by('-date_joined')[:5]
    pending_reports = Report.objects.filter(status='pending').count()
    
    # Top performers - Fixed: Count shoutouts received through ShoutOutRecipient model
    
    top_users = User.objects.annotate(
        shoutout_count=Count('sent_shoutouts'),
        received_count=Count('shoutoutrecipient')
    ).order_by('-shoutout_count')[:5]
    
    context = {
        'total_users': total_users,
        'new_users_today': new_users_today,
        'new_users_week': new_users_week,
        'total_shoutouts': total_shoutouts,
        'shoutouts_today': shoutouts_today,
        'shoutouts_week': shoutouts_week,
        'total_reactions': total_reactions,
        'total_comments': total_comments,
        'avg_shoutouts_per_user': round(avg_shoutouts_per_user, 2),
        'department_stats': department_stats,
        'recent_shoutouts': recent_shoutouts,
        'recent_users': recent_users,
        'pending_reports': pending_reports,
        'top_users': top_users,
        'today': today,
    }
    
    return render(request, 'shoutouts/admin/admin_dashboard.html', context)

# User management
@admin_required
def admin_users(request):
    users = User.objects.all().order_by('-date_joined')
    
    # Filtering
    department = request.GET.get('department', '')
    role = request.GET.get('role', '')
    search = request.GET.get('search', '')
    
    if department:
        users = users.filter(department__icontains=department)
    if role:
        users = users.filter(role=role)
    if search:
        users = users.filter(
            Q(email__icontains=search) |
            Q(username__icontains=search) |
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search)
        )
    
    # Pagination
    paginator = Paginator(users, 20)
    page = request.GET.get('page')
    users_page = paginator.get_page(page)
    
    departments = User.objects.values_list('department', flat=True).distinct()
    
    context = {
        'users': users_page,
        'departments': departments,
        'search': search,
        'selected_department': department,
        'selected_role': role,
    }
    
    return render(request, 'shoutouts/admin/admin_users.html', context)

# User detail view
@admin_required
def admin_user_detail(request, user_id):
    user = get_object_or_404(User, id=user_id)
    
    # User statistics - Fixed: Count received shoutouts through ShoutOutRecipient
    sent_shoutouts = user.sent_shoutouts.count()
    # Count shoutouts where user is a recipient
    received_shoutouts = ShoutOutRecipient.objects.filter(recipient=user).count()
    reactions_given = user.reaction_set.count()
    comments_given = user.comment_set.count()
    
    # Recent activity
    recent_shoutouts = user.sent_shoutouts.all().order_by('-created_at')[:10]
    recent_comments = user.comment_set.all().order_by('-created_at')[:10]
    
    context = {
        'user': user,
        'sent_shoutouts': sent_shoutouts,
        'received_shoutouts': received_shoutouts,
        'reactions_given': reactions_given,
        'comments_given': comments_given,
        'recent_shoutouts': recent_shoutouts,
        'recent_comments': recent_comments,
    }
    
    return render(request, 'shoutouts/admin/admin_user_detail.html', context)

# Shoutout management
@admin_required
def admin_shoutouts(request):
    shoutouts = ShoutOut.objects.select_related('sender').prefetch_related('recipients').order_by('-created_at')
    
    # Filtering
    sender = request.GET.get('sender', '')
    department = request.GET.get('department', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    
    if sender:
        shoutouts = shoutouts.filter(sender__email__icontains=sender)
    if department:
        shoutouts = shoutouts.filter(sender__department__icontains=department)
    if date_from:
        shoutouts = shoutouts.filter(created_at__date__gte=date_from)
    if date_to:
        shoutouts = shoutouts.filter(created_at__date__lte=date_to)
    
    # Pagination
    paginator = Paginator(shoutouts, 20)
    page = request.GET.get('page')
    shoutouts_page = paginator.get_page(page)
    
    context = {
        'shoutouts': shoutouts_page,
        'sender_filter': sender,
        'department_filter': department,
        'date_from': date_from,
        'date_to': date_to,
    }
    
    return render(request, 'shoutouts/admin/admin_shoutouts.html', context)

# Report management
@admin_required
def admin_reports(request):
    reports = Report.objects.select_related('shoutout', 'reported_by', 'reviewed_by').order_by('-created_at')
    
    # Filtering
    status = request.GET.get('status', '')
    reason = request.GET.get('reason', '')
    
    if status:
        reports = reports.filter(status=status)
    if reason:
        reports = reports.filter(reason=reason)
    
    # Pagination
    paginator = Paginator(reports, 20)
    page = request.GET.get('page')
    reports_page = paginator.get_page(page)
    
    context = {
        'reports': reports_page,
        'status_filter': status,
        'reason_filter': reason,
    }
    
    return render(request, 'shoutouts/admin/admin_reports.html', context)

# Report detail and resolution
# In admin_report_detail view, add action logs
@admin_required
def admin_report_detail(request, report_id):
    report = get_object_or_404(Report, id=report_id)
    
    # Get all actions related to this report
    action_logs = AdminLog.objects.filter(
        target_type='report',
        target_id=report_id
    ).select_related('admin').order_by('-timestamp')
    
    if request.method == 'POST':
        form = AdminReportForm(request.POST, instance=report)
        if form.is_valid():
            old_status = report.status
            report = form.save(commit=False)
            report.reviewed_by = request.user
            report.resolved_at = timezone.now()
            report.save()
            Notification.objects.create(
                user=report.reported_by,
                sender=request.user,
                notification_type='report',
                message=f"Your report #{report.id} has been updated",
                shoutout=report.shoutout,
                details=f"Status changed to {report.status}"  # <-- This 'details' is causing error
            )
            Notification.objects.create(
                user=report.reported_by,  # User who made the report
                sender=request.user,      # Admin who resolved it
                notification_type='report',
                message=f"Your report #{report.id} has been {report.get_status_display().lower()}"
                # No 'details' parameter - that's what was causing the error
            )
            
            # Determine action type based on status change
            if report.status == 'resolved':
                action = 'resolve_report'
                details = f"Resolved report: {report.get_reason_display()}"
                if report.resolution_notes:
                    details += f" - Notes: {report.resolution_notes}"
            elif report.status == 'dismissed':
                action = 'dismiss_report'
                details = f"Dismissed report: {report.get_reason_display()}"
                if report.resolution_notes:
                    details += f" - Notes: {report.resolution_notes}"
            elif old_status != report.status:
                action = 'edit'
                details = f"Changed status from {old_status} to {report.status}"
            else:
                action = 'edit'
                details = f"Updated report details"
            
            # Log the action
            AdminLog.objects.create(
                admin=request.user,
                action=action,
                target_type='report',
                target_id=report.id,
                details=details,
                ip_address=request.META.get('REMOTE_ADDR')
            )
            
            messages.success(request, f"Report #{report.id} has been updated.")
            return redirect('admin_report_detail', report_id=report_id)
    else:
        form = AdminReportForm(instance=report)
    
    context = {
        'report': report,
        'form': form,
        'action_logs': action_logs,  # Add action logs to context
    }
    
    return render(request, 'shoutouts/admin/admin_report_detail.html', context)
# Analytics dashboard
@admin_required
def admin_analytics(request):
    # Time period
    period = request.GET.get('period', 'week')
    
    if period == 'day':
        days = 1
    elif period == 'week':
        days = 7
    elif period == 'month':
        days = 30
    else:
        days = 7
    
    end_date = timezone.now().date()
    start_date = end_date - timedelta(days=days)
    
    # Generate daily data
    dates = []
    shoutout_counts = []
    user_counts = []
    reaction_counts = []
    comment_counts = []
    
    for i in range(days):
        date = start_date + timedelta(days=i)
        dates.append(date.strftime('%Y-%m-%d'))
        
        shoutout_count = ShoutOut.objects.filter(created_at__date=date).count()
        user_count = User.objects.filter(date_joined__date=date).count()
        reaction_count = Reaction.objects.filter(created_at__date=date).count()
        comment_count = Comment.objects.filter(created_at__date=date).count()
        
        shoutout_counts.append(shoutout_count)
        user_counts.append(user_count)
        reaction_counts.append(reaction_count)
        comment_counts.append(comment_count)
    
    # Department statistics
    department_data = User.objects.values('department').annotate(
        user_count=Count('id'),
        shoutout_count=Count('sent_shoutouts')
    ).order_by('-user_count')[:10]
    
    departments = [d['department'] for d in department_data]
    department_user_counts = [d['user_count'] for d in department_data]
    department_shoutout_counts = [d['shoutout_count'] for d in department_data]
    
    # Top users - Fixed: Count received shoutouts properly
    
    # Get all users with their sent shoutout count
    users_with_sent = User.objects.annotate(
        shoutouts_sent=Count('sent_shoutouts')
    )
    
    # Create a dictionary to store received counts
    received_counts = {}
    shoutout_recipients = ShoutOutRecipient.objects.values('recipient').annotate(
        received_count=Count('id')
    )
    
    for sr in shoutout_recipients:
        received_counts[sr['recipient']] = sr['received_count']
    
    # Combine the data
    top_users_list = []
    for user in users_with_sent.order_by('-shoutouts_sent')[:10]:
        received_count = received_counts.get(user.id, 0)
        top_users_list.append({
            'user': user,
            'shoutouts_sent': user.shoutouts_sent,
            'shoutouts_received': received_count
        })
    
    # Hourly activity
    hourly_activity = ShoutOut.objects.annotate(
        hour=ExtractHour('created_at')
    ).values('hour').annotate(
        count=Count('id')
    ).order_by('hour')
    
    hours = [f"{h}:00" for h in range(24)]
    hourly_counts = [0] * 24
    for activity in hourly_activity:
        hourly_counts[activity['hour']] = activity['count']
    
    # Calculate metrics for the template
    # 1. Total sums
    total_shoutouts_sum = sum(shoutout_counts)
    total_users_sum = sum(user_counts)
    total_reactions_sum = sum(reaction_counts)
    total_comments_sum = sum(comment_counts)
    
    # 2. Average daily shoutouts
    avg_daily_shoutouts = 0
    if shoutout_counts and len(shoutout_counts) > 0:
        avg_daily_shoutouts = total_shoutouts_sum / len(shoutout_counts)
    
    # 3. Peak activity hour
    peak_hour = 0
    if hourly_counts:
        max_count = max(hourly_counts)
        peak_hour = hourly_counts.index(max_count)
    
    # 4. Most active department
    most_active_dept = ""
    if department_user_counts:
        max_dept_index = department_user_counts.index(max(department_user_counts))
        if max_dept_index < len(departments):
            most_active_dept = departments[max_dept_index]
    
    # 5. Growth rate
    growth_rate = 0
    if user_counts and len(user_counts) > 1:
        first = user_counts[0]
        last = user_counts[-1]
        if first > 0:
            growth_rate = ((last - first) / first) * 100
    
    context = {
        'dates': json.dumps(dates),
        'shoutout_counts': json.dumps(shoutout_counts),
        'user_counts': json.dumps(user_counts),
        'reaction_counts': json.dumps(reaction_counts),
        'comment_counts': json.dumps(comment_counts),
        'departments': json.dumps(departments),
        'department_user_counts': json.dumps(department_user_counts),
        'department_shoutout_counts': json.dumps(department_shoutout_counts),
        'top_users': top_users_list,
        'hours': json.dumps(hours),
        'hourly_counts': json.dumps(hourly_counts),
        'period': period,
        'start_date': start_date,
        'end_date': end_date,
        
        # Add calculated metrics
        'total_shoutouts_sum': total_shoutouts_sum,
        'total_users_sum': total_users_sum,
        'total_reactions_sum': total_reactions_sum,
        'total_comments_sum': total_comments_sum,
        'avg_daily_shoutouts': round(avg_daily_shoutouts, 1),
        'peak_hour': peak_hour,
        'most_active_dept': most_active_dept,
        'growth_rate': round(growth_rate, 1),
    }
    
    return render(request, 'shoutouts/admin/admin_analytics.html', context)
# Content moderation
@admin_required
def admin_moderation(request):
    # Get flagged content
    reported_shoutouts = Report.objects.filter(
        status='pending',
        shoutout__isnull=False
    ).select_related('shoutout', 'reported_by')[:10]
    
    # Recent comments for moderation
    recent_comments = Comment.objects.select_related('user', 'shoutout').order_by('-created_at')[:20]
    
    # Recent messages (if applicable)
    recent_messages = PrivateMessage.objects.select_related('sender', 'recipient').order_by('-created_at')[:20]
    
    context = {
        'reported_shoutouts': reported_shoutouts,
        'recent_comments': recent_comments,
        'recent_messages': recent_messages,
    }
    
    return render(request, 'shoutouts/admin/admin_moderation.html', context)

# Delete content
@admin_required
def admin_delete_content(request, content_type, content_id):
    if request.method == 'POST':
        if content_type == 'shoutout':
            obj = get_object_or_404(ShoutOut, id=content_id)
            obj.delete()
            action = 'delete'
            message = f"ShoutOut #{content_id} has been deleted."
        elif content_type == 'comment':
            obj = get_object_or_404(Comment, id=content_id)
            obj.delete()
            action = 'delete'
            message = f"Comment #{content_id} has been deleted."
        elif content_type == 'message':
            obj = get_object_or_404(PrivateMessage, id=content_id)
            obj.delete()
            action = 'delete'
            message = f"Message #{content_id} has been deleted."
        else:
            messages.error(request, "Invalid content type.")
            return redirect('admin_moderation')
        
        # Log the action
        AdminLog.objects.create(
            admin=request.user,
            action=action,
            target_type=content_type,
            target_id=content_id,
            details=f"Deleted {content_type} #{content_id}",
            ip_address=request.META.get('REMOTE_ADDR')
        )
        
        messages.success(request, message)
    
    return redirect('admin_moderation')

# User actions (ban/unban)
@admin_required
def admin_toggle_user_status(request, user_id):
    user = get_object_or_404(User, id=user_id)
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'ban' and not user.is_superuser:
            user.is_active = False
            user.save()
            
            AdminLog.objects.create(
                admin=request.user,
                action='ban',
                target_type='user',
                target_id=user.id,
                details=f"Banned user {user.email}",
                ip_address=request.META.get('REMOTE_ADDR')
            )
            
            messages.success(request, f"User {user.email} has been banned.")
        
        elif action == 'unban':
            user.is_active = True
            user.save()
            
            AdminLog.objects.create(
                admin=request.user,
                action='unban',
                target_type='user',
                target_id=user.id,
                details=f"Unbanned user {user.email}",
                ip_address=request.META.get('REMOTE_ADDR')
            )
            
            messages.success(request, f"User {user.email} has been unbanned.")
    
    return redirect('admin_user_detail', user_id=user_id)

# Export data
@admin_required
def admin_export_data(request):
    export_type = request.GET.get('type', 'users')
    
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{export_type}_{timezone.now().date()}.csv"'
    
    writer = csv.writer(response)
    
    if export_type == 'users':
        writer.writerow(['ID', 'Email', 'Username', 'Department', 'Role', 'Joined Date', 'Active'])
        users = User.objects.all().values_list('id', 'email', 'username', 'department', 'role', 'date_joined', 'is_active')
        for user in users:
            writer.writerow(user)
    
    elif export_type == 'shoutouts':
        writer.writerow(['ID', 'Sender', 'Message', 'Recipients', 'Created At', 'Image'])
        shoutouts = ShoutOut.objects.select_related('sender').prefetch_related('recipients__recipient')  # Add __recipient here
        for shoutout in shoutouts:
            recipients = ', '.join([r.recipient.email for r in shoutout.recipients.all()])  # Change r.email to r.recipient.email
            writer.writerow([
                shoutout.id,
                shoutout.sender.email,
                shoutout.message[:100],
                recipients,
                shoutout.created_at,
                'Yes' if shoutout.image else 'No'
            ])
    
    elif export_type == 'reports':
        writer.writerow(['ID', 'ShoutOut ID', 'Reported By', 'Reason', 'Status', 'Created At'])
        reports = Report.objects.select_related('reported_by')
        for report in reports:
            writer.writerow([
                report.id,
                report.shoutout.id,
                report.reported_by.email,
                report.get_reason_display(),
                report.get_status_display(),
                report.created_at
            ])
            
    
    return response

# Admin logs
@admin_required
def admin_logs(request):
    logs = AdminLog.objects.select_related('admin').order_by('-timestamp')
    
    # Filtering
    action = request.GET.get('action', '')
    target_type = request.GET.get('target_type', '')
    admin = request.GET.get('admin', '')
    
    if action:
        logs = logs.filter(action=action)
    if target_type:
        logs = logs.filter(target_type=target_type)
    if admin:
        logs = logs.filter(admin__email__icontains=admin)
    
    # Pagination
    paginator = Paginator(logs, 50)
    page = request.GET.get('page')
    logs_page = paginator.get_page(page)
    
    context = {
        'logs': logs_page,
        'action_filter': action,
        'target_type_filter': target_type,
        'admin_filter': admin,
    }
    
    return render(request, 'shoutouts/admin/admin_logs.html', context)
# admin_views.py - Add these views
# admin_views.py - Fix the admin_notifications view
@admin_required
def admin_notifications(request):
    """Admin notification center"""
    # Get notifications for current admin user
    notifications = Notification.objects.filter(user=request.user).select_related('sender', 'shoutout').order_by('-created_at')
    
    # Apply filters
    filter_type = request.GET.get('filter', '')
    notification_type = request.GET.get('type', '')
    
    if filter_type == 'unread':
        notifications = notifications.filter(is_read=False)
    elif filter_type == 'today':
        today = timezone.now().date()
        notifications = notifications.filter(created_at__date=today)
    
    if notification_type:
        notifications = notifications.filter(notification_type=notification_type)
    
    # Statistics - These should be for current user only
    total_notifications = Notification.objects.filter(user=request.user).count()
    unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
    report_notifications = Notification.objects.filter(user=request.user, notification_type='report').count()
    today_count = Notification.objects.filter(user=request.user, created_at__date=timezone.now().date()).count()
    
    # Pagination
    paginator = Paginator(notifications, 20)
    page = request.GET.get('page')
    notifications_page = paginator.get_page(page)
    
    context = {
        'notifications': notifications_page,
        'total_notifications': total_notifications,
        'unread_count': unread_count,
        'report_notifications': report_notifications,
        'today_count': today_count,
        'filter_type': filter_type or notification_type,
    }
    
    return render(request, 'shoutouts/admin/admin_notifications.html', context)

@admin_required
def mark_notification_read(request, notification_id):
    """Mark notification as read"""
    notification = get_object_or_404(Notification, id=notification_id, user=request.user)
    notification.is_read = True
    notification.save()
    
    return JsonResponse({'success': True})

@admin_required
def mark_all_notifications_read(request):
    """Mark all notifications as read"""
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return JsonResponse({'success': True})

@admin_required
def delete_notification(request, notification_id):
    """Delete a notification"""
    notification = get_object_or_404(Notification, id=notification_id, user=request.user)
    notification.delete()
    return JsonResponse({'success': True})

@admin_required
def clear_all_notifications(request):
    """Clear all notifications"""
    Notification.objects.filter(user=request.user).delete()
    return JsonResponse({'success': True})

@admin_required
def check_new_notifications(request):
    """Check for new notifications (AJAX endpoint)"""
    last_check = request.GET.get('last_check', '')
    
    if last_check:
        try:
            last_check_time = datetime.fromisoformat(last_check.replace('Z', '+00:00'))
            new_count = Notification.objects.filter(
                user=request.user,
                created_at__gt=last_check_time,
                is_read=False
            ).count()
        except:
            new_count = Notification.objects.filter(user=request.user, is_read=False).count()
    else:
        new_count = Notification.objects.filter(user=request.user, is_read=False).count()
    
    return JsonResponse({
        'has_new': new_count > 0,
        'count': new_count
    })
# Add to admin_views.py
from shoutouts.models import UserLog
@admin_required
def admin_user_logs(request):
    """View all user activity logs"""
    logs = UserLog.objects.select_related('user').order_by('-created_at')
    
    # Filtering
    user_id = request.GET.get('user_id', '')
    action = request.GET.get('action', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    search = request.GET.get('search', '')
    
    if user_id:
        logs = logs.filter(user_id=user_id)
    if action:
        logs = logs.filter(action=action)
    if date_from:
        logs = logs.filter(created_at__date__gte=date_from)
    if date_to:
        logs = logs.filter(created_at__date__lte=date_to)
    if search:
        logs = logs.filter(
            Q(user__email__icontains=search) |
            Q(user__username__icontains=search) |
            Q(details__icontains=search) |
            Q(ip_address__icontains=search)
        )
    
    # Get filter options
    users = User.objects.all().order_by('email')
    actions = UserLog.ACTION_CHOICES
    
    # Statistics
    total_logs = logs.count()
    today_logs = logs.filter(created_at__date=timezone.now().date()).count()
    unique_users_today = logs.filter(
        created_at__date=timezone.now().date()
    ).values('user').distinct().count()
    
    # Get top active users
    from django.db.models import Count
    top_users = User.objects.annotate(
        log_count=Count('user_logs')
    ).order_by('-log_count')[:10]
    
    # Get most common actions
    common_actions = UserLog.objects.values('action').annotate(
        count=Count('id')
    ).order_by('-count')[:10]
    
    # Pagination
    paginator = Paginator(logs, 50)
    page = request.GET.get('page')
    logs_page = paginator.get_page(page)
    
    context = {
        'logs': logs_page,
        'users': users,
        'actions': actions,
        'total_logs': total_logs,
        'today_logs': today_logs,
        'unique_users_today': unique_users_today,
        'top_users': top_users,
        'common_actions': common_actions,
        'user_id_filter': user_id,
        'action_filter': action,
        'date_from': date_from,
        'date_to': date_to,
        'search': search,
    }
    
    return render(request, 'shoutouts/admin/admin_user_logs.html', context)

@admin_required
def admin_user_logs_detail(request, user_id):
    """View detailed logs for a specific user"""
    user = get_object_or_404(User, id=user_id)
    
    # Get user logs
    logs = UserLog.objects.filter(user=user).order_by('-created_at')
    
    # Statistics
    total_logs = logs.count()
    today_logs = logs.filter(created_at__date=timezone.now().date()).count()
    
    # Activity by date
    from django.db.models.functions import TruncDate
    from django.db.models import Count
    
    activity_by_date = logs.annotate(
        date=TruncDate('created_at')
    ).values('date').annotate(
        count=Count('id')
    ).order_by('-date')[:30]  # Last 30 days
    
    # Activity by action type
    activity_by_action = logs.values('action').annotate(
        count=Count('id')
    ).order_by('-count')
    
    # Recent sessions (based on login/logout)
    sessions = []
    session_logs = logs.filter(action__in=['login', 'logout']).order_by('-created_at')[:20]
    
    # Pagination
    paginator = Paginator(logs, 50)
    page = request.GET.get('page')
    logs_page = paginator.get_page(page)
    
    context = {
        'user': user,
        'logs': logs_page,
        'total_logs': total_logs,
        'today_logs': today_logs,
        'activity_by_date': activity_by_date,
        'activity_by_action': activity_by_action,
        'session_logs': session_logs,
    }
    
    return render(request, 'admin_user_logs_detail.html', context)
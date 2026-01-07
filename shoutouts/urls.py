from django.urls import path
from . import views,admin_views

urlpatterns = [
    path('feed/', views.shoutout_feed, name='shoutout_feed'),        # /shoutouts/  -> feed
    path('create/', views.create_shoutout, name='create_shoutout'),
    path('create/', views.create_shoutout, name='create_shoutout'),
path('feed/', views.shoutout_feed, name='shoutout_feed'),
path('edit/<int:shoutout_id>/', views.edit_shoutout, name='edit_shoutout'),
path('delete/<int:id>/', views.delete_shoutout, name='delete_shoutout'),

path("react/<int:shoutout_id>/<str:emoji>/", views.add_reaction, name="add_reaction"),

path("comment/<int:shoutout_id>/", views.add_comment, name="add_comment"),

path('ajax/comment/add/<int:id>/', views.add_comment_ajax, name='add_comment_ajax'),
    path('ajax/comment/edit/<int:id>/', views.edit_comment_ajax, name='edit_comment_ajax'),
    path('ajax/comment/delete/<int:id>/', views.delete_comment_ajax, name='delete_comment_ajax'),

    path('ajax/react/toggle/<int:id>/', views.toggle_reaction_ajax, name='toggle_reaction_ajax'),

    # infinite scroll page loader
    path('feed/page/<int:page>/', views.shoutout_feed_page, name='shoutout_feed_page'),
  # /shoutouts/create/ -> create form
  path("reactors/<int:shoutout_id>/<str:emoji>/", views.get_reactors, name="get_reactors"),
  path("ajax/comments/<int:shoutout_id>/", views.ajax_load_comments, name="ajax_load_comments"),
  path('comment/reply/<int:shout_id>/', views.add_reply_ajax, name='add_reply_ajax'),
  #data
  path('ajax/modal/<int:shoutout_id>/', views.modal_shoutout_data, name='modal_shoutout_data'),

#comments likes 
# In your urls.py
path("feed/page/<int:page>/", views.shoutout_feed_page, name="shoutout_feed_page"),
path('ajax/comment/like/<int:comment_id>/', views.toggle_comment_like, name='toggle_comment_like'),
path('ajax/comment/likers/<int:comment_id>/', views.get_comment_likers, name='get_comment_likers'),
 path('dashboard/', views.dashboard, name='dashboard'),
    path('dashboard/api/analytics/', views.dashboard_analytics_api, name='dashboard_analytics_api'),
    path('dashboard/api/stats/', views.user_stats_api, name='user_stats_api'),
    path('dashboard/api/stats/<int:user_id>/', views.user_stats_api, name='user_stats_api_detail'),
    path('dashboard/api/leaderboard/', views.leaderboard_api, name='leaderboard_api'),
    #edit and delete shoutputs 
     path('test-edit/<int:shoutout_id>/', views.test_edit, name='test_edit'),
     # urls.py
path('api/reaction-counts/<int:shoutout_id>/', views.get_reaction_counts, name='get_reaction_counts'),
# urls.py
path('ajax/delete/<int:shoutout_id>/', views.delete_shoutout_ajax, name='delete_shoutout_ajax'),
#profiles
  path('profile/', views.profile_page, name='profile_page'),
    path('profile/edit/', views.edit_profile, name='edit_profile'),
    path('profile/activity/', views.user_activity, name='user_activity'),
      path('profile/', views.profile_page, name='profile_page'),
    path('profile/edit/', views.edit_profile, name='edit_profile'),
    path('profile/activity/', views.user_activity, name='user_activity'),
    path('profile/update-picture/', views.update_profile_picture, name='update_profile_picture'),
    path('api/shoutouts/create/', views.create_shoutout, name='create_shoutout'),
    path('api/shoutouts/react/', views.add_reaction, name='add_reaction'),
    path('api/shoutouts/comment/', views.add_comment, name='add_comment'),
  path('profile/<int:user_id>/', views.user_profile, name='user_profile'),
  # urls.py
path('profile/<int:user_id>/modal/', views.user_profile_modal, name='user_profile_modal'),
path('api/<int:shoutout_id>/', views.shoutout_detail_api, name='shoutout_detail_api'),
#inststststtsttssttsstts
path('api/user/<int:user_id>/instagram-profile/', views.instagram_profile_api, name='instagram_profile_api'),
    path('api/user/<int:user_id>/posts/', views.user_posts_api, name='user_posts_api'),
    path('api/user/<int:user_id>/received/', views.user_received_api, name='user_received_api'),
    path('api/instagram/profile/<int:user_id>/', views.instagram_profile_api, name='instagram_profile_api'),
path('api/instagram/posts/<int:user_id>/', views.user_posts_api, name='user_posts_api'),
path('api/instagram/received/<int:user_id>/', views.user_received_api, name='user_received_api'),
path('api/instagram/all-posts/<int:user_id>/', views.all_user_posts_api, name='all_user_posts_api'),
path('api/instagram/all-received/<int:user_id>/', views.all_user_received_api, name='all_user_received_api'),
path('my/', views.myshoutouts, name='my'),












#path('messages/',views.messages,name='messages'),
#path('conversation/<int:user_id>/', views.conversation, name='conversation'),

 path('notifications/', views.notifications, name='notifications'),
    path('notifications/<uuid:notification_id>/read/', views.mark_notification_read, name='mark_notification_read'),
    path('notifications/mark-all-read/', views.mark_all_notifications_read, name='mark_all_notifications_read'),
    path('notifications/unread-count/', views.get_unread_count, name='get_unread_count'),
    
    # Messages
  
    path('shoutout/<int:shoutout_id>/', views.shoutout_detail_page, name='shoutout_detail_page'),
    path('shoutout/<int:shoutout_id>/', views.shoutout_detail_page, name='shoutout_detail_page'),
    path('api/shoutout/<int:shoutout_id>/', views.shoutout_detail_api, name='shoutout_detail_api'),



    
 path('messages/', views.instagram_messages, name='instagram_messages'),
    path('messages/conversation/<int:user_id>/', views.conversation_view, name='conversation_view'),
    
    # API endpoints for AJAX
    path('messages/api/conversations/', views.get_conversations, name='get_conversations'),
    path('messages/api/conversation/<int:user_id>/', views.get_conversation_messages, name='get_conversation_messages_api'),
    path('messages/send/<int:user_id>/', views.send_enhanced_message, name='send_message'),
    path('messages/like/<uuid:message_id>/', views.like_message, name='like_message'),
    path('messages/delete/<uuid:message_id>/', views.delete_message, name='delete_message'),
    path('messages/unsend/<uuid:message_id>/', views.unsend_message, name='unsend_message'),
    path('messages/upload-image/', views.upload_message_image, name='upload_message_image'),
    path('messages/typing/<int:user_id>/', views.typing_indicator, name='typing_indicator'),
    path('messages/typing-status/<int:user_id>/', views.typing_status, name='typing_status'),
     #guru new 
     
 path('messages/', views.instagram_messages, name='instagram_messages'),
    path('messages/conversation/<int:user_id>/', views.conversation_view, name='conversation_view'),
    
    # API endpoints for AJAX
    path('messages/api/conversations/', views.get_conversations, name='get_conversations'),
    path('messages/api/conversation/<int:user_id>/', views.get_conversation_messages, name='get_conversation_messages_api'),
    path('messages/send/<int:user_id>/', views.send_enhanced_message, name='send_message'),
    path('messages/like/<uuid:message_id>/', views.like_message, name='like_message'),
    path('messages/delete/<uuid:message_id>/', views.delete_message, name='delete_message'),
    path('messages/unsend/<uuid:message_id>/', views.unsend_message, name='unsend_message'),
    path('messages/upload-image/', views.upload_message_image, name='upload_message_image'),
    path('messages/typing/<int:user_id>/', views.typing_indicator, name='typing_indicator'),
    path('messages/typing-status/<int:user_id>/', views.typing_status, name='typing_status'),
     
    # New URLs for enhanced features
    path('messages/react/<uuid:message_id>/', views.react_to_message, name='react_to_message'),
    path('messages/reactions/<uuid:message_id>/', views.get_message_reactions, name='get_message_reactions'),
    path('messages/call/start/<int:user_id>/', views.start_call, name='start_call'),
    path('messages/call/answer/<uuid:call_id>/', views.answer_call, name='answer_call'),
    path('messages/call/end/<uuid:call_id>/', views.end_call, name='end_call'),
    path('messages/call/status/<uuid:call_id>/', views.call_status, name='call_status'),
    path('messages/call/reject/<uuid:call_id>/', views.reject_call, name='reject_call'),
    #path('messages/call/notify/<int:user_id>/', views.notify_call, name='notify_call'),
    path('messages/call/incoming/', views.incoming_calls, name='incoming_calls'),
    path('messages/stickers/', views.get_stickers, name='get_stickers'),
    path('messages/search-gifs/', views.search_gifs, name='search_gifs'),
    path('messages/call-history/', views.get_call_history, name='get_call_history'),
    path('messages/call-history/<uuid:user_id>/', views.get_call_history, name='get_user_call_history'),
    path('messages/info/<uuid:message_id>/', views.message_info, name='message_info'),
    path('messages/forward/<uuid:message_id>/', views.forward_message, name='forward_message'),
    path('messages/media/<uuid:user_id>/', views.get_conversation_media, name='conversation_media'),
    
    # Typing indicators
    path('messages/typing/<uuid:user_id>/', views.typing_indicator, name='typing_indicator'),
    path('messages/typing-status/<uuid:user_id>/', views.typing_status, name='typing_status'),
    #gifs
path('messages/stickers/', views.get_stickers, name='get_stickers'),
path('messages/search-gifs/', views.search_gifs, name='search_gifs'),
path('messages/media/<int:user_id>/', views.get_media, name='get_media'),
#leaderboard
path('leaderboard/', views.leaderboard, name='leaderboard'),


















   path('api/stats/', views.api_stats, name='api_stats'),
    path('api/leaderboard/', views.api_leaderboard, name='api_leaderboard'),
    path('analytics/', views.analytics_dashboard, name='analytics_dashboard'),
    path('analytics/<str:time_filter>/', views.analytics_dashboard, name='analytics_dashboard_filtered'),


   path('settings/', views.settings_page, name='settings'),
    path('settings/profile/', views.profile_settings, name='profile_settings'),
    path('settings/theme/', views.theme_settings, name='theme_settings'),
    path('settings/notifications/', views.notification_settings, name='notification_settings'),
    path('settings/language/', views.language_settings, name='language_settings'),
    path('settings/privacy/', views.privacy_settings, name='privacy_settings'),
    path('settings/security/', views.security_settings, name='security_settings'),
    path('settings/password/', views.change_password, name='change_password'),
    path('settings/account/', views.account_settings, name='account_settings'),
    path('report/', views.create_report, name='create_report'),
    path('api/theme/quick-change/', views.quick_change_theme, name='quick_change_theme'),









 # Admin URLs
    path('admin/dashboard/', admin_views.admin_dashboard, name='admin_dashboard'),
    path('admin/users/', admin_views.admin_users, name='admin_users'),
    path('admin/users/<int:user_id>/', admin_views.admin_user_detail, name='admin_user_detail'),
    path('admin/shoutouts/', admin_views.admin_shoutouts, name='admin_shoutouts'),
    path('admin/reports/', admin_views.admin_reports, name='admin_reports'),
    path('admin/reports/<int:report_id>/', admin_views.admin_report_detail, name='admin_report_detail'),
    path('admin/analytics/', admin_views.admin_analytics, name='admin_analytics'),
    path('admin/moderation/', admin_views.admin_moderation, name='admin_moderation'),
    path('admin/delete/<str:content_type>/<int:content_id>/', admin_views.admin_delete_content, name='admin_delete_content'),
    path('admin/toggle-user/<int:user_id>/', admin_views.admin_toggle_user_status, name='admin_toggle_user_status'),
    path('admin/export/', admin_views.admin_export_data, name='admin_export_data'),
    path('admin/logs/', admin_views.admin_logs, name='admin_logs'),
    path('my-reports/', views.my_reports, name='my_reports'),
    #admin urls notification
    path('admin/notifications/', admin_views.admin_notifications, name='admin_notifications'),
    path('notifications/<uuid:notification_id>/mark-read/', admin_views.mark_notification_read, name='mark_notification_read'),
    path('notifications/mark-all-read/', admin_views.mark_all_notifications_read, name='mark_all_notifications_read'),
    path('notifications/<uuid:notification_id>/delete/', admin_views.delete_notification, name='delete_notification'),
    path('notifications/clear-all/', admin_views.clear_all_notifications, name='clear_all_notifications'),
    path('notifications/check-new/', admin_views.check_new_notifications, name='check_new_notifications'),
    path('admin/user-logs/', admin_views.admin_user_logs, name='admin_user_logs'),
    path('admin/user-logs/<int:user_id>/', admin_views.admin_user_logs_detail, name='admin_user_logs_detail'),


    #profiles
    path('api/shoutout/<int:shoutout_id>/', views.shoutout_detail_api, name='shoutout_detail_api'),
    path('api/reaction/toggle/<int:shoutout_id>/', views.toggle_reaction_api, name='toggle_reaction_api'),
    path('api/reactors/<int:shoutout_id>/<str:emoji>/', views.get_reactors_api, name='get_reactors_api'),
    path('api/comments/<int:shoutout_id>/', views.add_comment_ajax, name='get_shoutout_comments_api'),
    path('api/comment/add/<int:shoutout_id>/', views.add_comment_api, name='add_comment_api'),
    path('api/comment/like/<int:comment_id>/', views.toggle_comment_like_api, name='toggle_comment_like_api'),
   
    
    # Instagram API endpoints
    path('api/instagram/profile/<int:user_id>/', views.instagram_profile_api, name='instagram_profile_api'),
    path('api/instagram/all-posts/<int:user_id>/', views.all_user_posts_api, name='all_user_posts_api'),
    path('api/instagram/all-received/<int:user_id>/', views.all_user_received_api, name='all_user_received_api'),






















#saperate page
    path('call/<uuid:call_id>/', views.call_page, name='call_page'),
    path('call/to/<int:user_id>/', views.call_page, name='start_call_page'),
    
    # Call API endpoints
    path('messages/call/start/<int:user_id>/', views.start_call, name='start_call'),
    path('messages/call/answer/<uuid:call_id>/', views.answer_call, name='answer_call'),
    path('messages/call/end/<uuid:call_id>/', views.end_call, name='end_call'),
    path('messages/call/status/<uuid:call_id>/', views.call_status, name='call_status'),
    path('messages/call/reject/<uuid:call_id>/', views.reject_call, name='reject_call'),




    
    
]

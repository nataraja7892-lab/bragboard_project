from django.apps import AppConfig


class ShoutoutsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "shoutouts"
# shoutouts/apps.py
from django.apps import AppConfig

class ShoutoutsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'shoutouts'
    
    def ready(self):
        import shoutouts.signals
# shoutouts/apps.py
from django.apps import AppConfig

class ShoutoutsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'shoutouts'
    
    def ready(self):
        import shoutouts.signals  # This connects the signals        
# shoutouts/apps.py
from django.contrib import admin

class ShoutOutsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'shoutouts'
    
    def ready(self):
        # Register admin site customization
        admin.site.site_header = "BragBoard Administration"
        admin.site.site_title = "BragBoard Admin"
        admin.site.index_title = "Welcome to BragBoard Admin Portal"        
class ShoutoutsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'shoutouts'
    
    def ready(self):
        # Import signals
        import shoutouts.signals 
        import shoutouts.user_logs_signals       
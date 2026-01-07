# accounts/context_processors.py
from social_django.models import UserSocialAuth

def social_auth_providers(request):
    """Add social auth providers to context"""
    providers = []
    
    if request.user.is_authenticated:
        social_accounts = UserSocialAuth.objects.filter(user=request.user)
        providers = [account.provider for account in social_accounts]
    
    return {
        'connected_social_accounts': providers,
        'has_google_auth': 'google-oauth2' in providers,
        'has_github_auth': 'github' in providers,
    }
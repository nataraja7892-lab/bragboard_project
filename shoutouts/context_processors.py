# context_processors.py (create this file in your app)
from django.conf import settings

def theme_context(request):
    """Add theme settings to all templates"""
    theme = request.session.get('theme', 'light')
    language = request.session.get('language', 'en')
    font_size = request.session.get('font_size', '16')
    density = request.session.get('density', 'comfortable')
    
    return {
        'theme': theme,
        'language': language,
        'font_size': font_size,
        'density': density,
        'css_variables': get_css_variables(theme),
    }

def get_css_variables(theme):
    """Return CSS variables based on theme"""
    themes = {
        'light': {
            '--primary-color': '#4c6ef5',
            '--primary-dark': '#3b5bdb',
            '--bg-color': '#ffffff',
            '--bg-secondary': '#f8f9fa',
            '--text-color': '#333333',
            '--text-secondary': '#666666',
            '--border-color': '#e0e6ed',
            '--card-bg': '#ffffff',
            '--shadow-color': 'rgba(0,0,0,0.08)',
        },
        'dark': {
            '--primary-color': '#6c8ef5',
            '--primary-dark': '#5b7bdb',
            '--bg-color': '#1a1a1a',
            '--bg-secondary': '#2d2d2d',
            '--text-color': '#ffffff',
            '--text-secondary': '#cccccc',
            '--border-color': '#444444',
            '--card-bg': '#2d2d2d',
            '--shadow-color': 'rgba(0,0,0,0.3)',
        },
        'blue': {
            '--primary-color': '#4c6ef5',
            '--primary-dark': '#3b5bdb',
            '--bg-color': '#0a1929',
            '--bg-secondary': '#132f4c',
            '--text-color': '#e6f1ff',
            '--text-secondary': '#a8b2d1',
            '--border-color': '#1e4976',
            '--card-bg': '#132f4c',
            '--shadow-color': 'rgba(0,0,0,0.4)',
        }
    }
    
    return themes.get(theme, themes['light'])
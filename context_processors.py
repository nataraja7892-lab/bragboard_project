# context_processors.py
def theme_context(request):
    """Add theme settings to all templates"""
    theme_settings = request.session.get('theme_settings', {})
    
    # Default theme settings
    default_theme = {
        'theme': 'light',
        'color_scheme': 'default',
        'compact_mode': False
    }
    
    # Merge with session settings
    theme = {**default_theme, **theme_settings}
    
    # Generate CSS variables based on theme
    css_variables = generate_css_variables(theme)
    
    return {
        'theme_settings': theme,
        'css_variables': css_variables,
    }

def generate_css_variables(theme):
    """Generate CSS variables based on theme settings"""
    color_schemes = {
        'default': {
            'primary': '#4c6ef5',
            'primary-dark': '#3b5bdb',
            'secondary': '#6c757d',
            'success': '#40c057',
            'warning': '#fab005',
            'danger': '#e53e3e',
        },
        'green': {
            'primary': '#40c057',
            'primary-dark': '#2f9e44',
            'secondary': '#6c757d',
            'success': '#40c057',
            'warning': '#fab005',
            'danger': '#e53e3e',
        },
        'purple': {
            'primary': '#9c36b5',
            'primary-dark': '#862e9c',
            'secondary': '#6c757d',
            'success': '#40c057',
            'warning': '#fab005',
            'danger': '#e53e3e',
        },
        'orange': {
            'primary': '#fd7e14',
            'primary-dark': '#e8590c',
            'secondary': '#6c757d',
            'success': '#40c057',
            'warning': '#fab005',
            'danger': '#e53e3e',
        },
        'red': {
            'primary': '#e53e3e',
            'primary-dark': '#c53030',
            'secondary': '#6c757d',
            'success': '#40c057',
            'warning': '#fab005',
            'danger': '#e53e3e',
        }
    }
    
    colors = color_schemes.get(theme['color_scheme'], color_schemes['default'])
    
    return {
        'primary_color': colors['primary'],
        'primary_dark': colors['primary-dark'],
        'secondary_color': colors['secondary'],
        'success_color': colors['success'],
        'warning_color': colors['warning'],
        'danger_color': colors['danger'],
        'theme_mode': theme['theme'],
        'compact_mode': 'true' if theme['compact_mode'] else 'false'
    }
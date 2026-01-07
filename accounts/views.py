import random
from django.core.mail import send_mail
from django.shortcuts import render, redirect
from .forms import RegisterForm
from .models import User, EmailOTP

def register_view(request):
    message = ""
    errors = {}

    if request.method == 'POST':
        form = RegisterForm(request.POST, request.FILES)

        if form.is_valid():
            # Create inactive user
            user = form.save(commit=False)
            user.is_active = False
            
            # Save all additional fields
            user.first_name = form.cleaned_data.get('first_name', '')
            user.last_name = form.cleaned_data.get('last_name', '')
            user.email = form.cleaned_data.get('email', '')
            user.department = form.cleaned_data.get('department', '')
            user.role = form.cleaned_data.get('role', 'employee')
            user.phone = form.cleaned_data.get('phone', '')
            user.bio = form.cleaned_data.get('bio', '')
            user.job_title = form.cleaned_data.get('job_title', '')
            user.location = form.cleaned_data.get('location', '')
            user.skills = form.cleaned_data.get('skills', '')
            
            # Handle profile image
            if 'profile_image' in request.FILES:
                user.profile_image = request.FILES['profile_image']
            
            user.save()

            # Generate OTP
            otp = str(random.randint(100000, 999999))

            # Save OTP
            EmailOTP.objects.create(email=user.email, otp=otp)

            # Send email
            send_mail(
                "Your BragBoard OTP Verification",
                f"Your OTP is: {otp}",
                "yourgmail@gmail.com",
                [user.email],
                fail_silently=False,
            )

            request.session["verify_email"] = user.email
            return redirect('verify_otp')

        else:
            message = "Registration failed! Please correct the errors below."
            errors = form.errors  # 💛 SEND FORM ERRORS TO TEMPLATE

    else:
        form = RegisterForm()

    return render(request, 'accounts/register.html', {
        'form': form,
        'message': message,
        'errors': errors
    })





from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from .models import User

# accounts/views.py
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from .models import User

def login_view(request):
    message = ""

    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            message = "Email not found"
            return render(request, 'accounts/login.html', {'error': message})

        # Check if user is active
        if not user.is_active:
            message = "Please verify your email before logging in."
            return render(request, 'accounts/login.html', {'error': message})

        # Block admin users from employee login page
        if user.role == "admin":
            message = "Admins must use the ADMIN LOGIN page."
            return render(request, 'accounts/login.html', {'error': message})

        # Authenticate employee
        user = authenticate(request, username=email, password=password)

        if user:
            login(request, user)
            return redirect('dashboard')  # Employee dashboard
        else:
            message = "Incorrect password"

    # Check if social auth URLs are available
    has_social_auth = False
    try:
        from django.urls import reverse
        reverse('social:begin', args=['google-oauth2'])
        has_social_auth = True
    except:
        has_social_auth = False

    return render(request, 'accounts/login.html', {
        'error': message,
        'has_social_auth': has_social_auth
    })
def admin_login_view(request):
    message = ""
    
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        
        print(f"Login attempt: {email}")  # Debug
        
        # First, try to get the user by email
        try:
            user = User.objects.get(email=email)
            print(f"User found: {user.username}, is_superuser: {user.is_superuser}, role: {getattr(user, 'role', 'Not set')}")  # Debug
            
            # IMPORTANT: Check if user is superuser OR has admin role
            # Use getattr with default value in case role field doesn't exist for superuser
            user_role = getattr(user, 'role', None)
            
            if not (user.is_superuser or user_role == "admin"):
                print("User is not admin/superuser - blocking")  # Debug
                message = "This login is only for ADMIN users or Superusers."
                return render(request, 'accounts/admin_login.html', {'error': message})
            
            # Now authenticate with BOTH email and username
            # Try with email first (as username)
            authenticated_user = authenticate(request, username=email, password=password)
            
            # If that fails, try with actual username
            if not authenticated_user:
                authenticated_user = authenticate(request, username=user.username, password=password)
            
            print(f"Authentication result: {authenticated_user}")  # Debug
            
            if authenticated_user:
                # Double-check: Ensure authenticated user is admin/superuser
                auth_user_role = getattr(authenticated_user, 'role', None)
                if not (authenticated_user.is_superuser or auth_user_role == "admin"):
                    message = "Access denied. Admin privileges required."
                    return render(request, 'accounts/admin_login.html', {'error': message})
                
                # Login successful
                login(request, authenticated_user)
                print(f"Login successful! User: {authenticated_user.username}, Superuser: {authenticated_user.is_superuser}")  # Debug
                
                # Redirect to admin dashboard
                return redirect('admin_dashboard')
            else:
                message = "Incorrect password"
                print("Authentication failed - wrong password")  # Debug
                
        except User.DoesNotExist:
            message = "Admin email not found"
            print("User does not exist in database")  # Debug
    
    return render(request, 'accounts/admin_login.html', {'error': message})




    

def logout_view(request):
    logout(request)
    return redirect('login')
from django.contrib.auth.decorators import login_required


def verify_otp(request):
    message = ""
    email = request.session.get("verify_email")  # 💛 fetch email from session

    if not email:
        return redirect("register")  # no session = no verification

    if request.method == "POST":
        otp_entered = request.POST.get("otp")

        try:
            otp_obj = EmailOTP.objects.filter(email=email).latest('created_at')
        except EmailOTP.DoesNotExist:
            message = "No OTP found for this email"
            return render(request, "accounts/verify_otp.html", {"message": message, "email": email})

        if otp_obj.otp == otp_entered:
            user = User.objects.get(email=email)
            user.is_active = True
            user.save()
            return redirect("login")
        else:
            message = "Incorrect OTP"

    return render(request, "accounts/verify_otp.html", {"message": message, "email": email})


def forgot_password(request):
    msg = ""

    if request.method == "POST":
        email = request.POST.get("email")

        try:
            User.objects.get(email=email)
        except User.DoesNotExist:
            msg = "Email not registered"
            return render(request, "accounts/forgot_password.html", {"msg": msg})

        otp = str(random.randint(100000, 999999))
        EmailOTP.objects.create(email=email, otp=otp)

        send_mail(
            "Your Password Reset OTP",
            f"Your OTP is: {otp}",
            "yourgmail@gmail.com",
            [email],
        )

        request.session['reset_email'] = email
        return redirect("reset_password_otp")

    return render(request, "accounts/forgot_password.html", {"msg": msg})
def reset_password_otp(request):
    msg = ""
    email = request.session.get('reset_email')

    if not email:
        return redirect("forgot_password")

    if request.method == "POST":
        otp_entered = request.POST.get("otp")
        new_pass = request.POST.get("password")

        try:
            otp_obj = EmailOTP.objects.filter(email=email).latest('created_at')
        except EmailOTP.DoesNotExist:
            msg = "OTP not found"
            return render(request, "accounts/reset_password_otp.html", {"msg": msg})

        if otp_obj.otp == otp_entered:
            user = User.objects.get(email=email)
            user.set_password(new_pass)
            user.save()
            return redirect("login")
        else:
            msg = "Invalid OTP"

    return render(request, "accounts/reset_password_otp.html", {"msg": msg})
import time
def resend_otp(request):
    email = request.session.get("verify_email")

    if not email:
        return redirect("register")

    # Generate new OTP
    otp = str(random.randint(100000, 999999))

    # Save new OTP
    EmailOTP.objects.create(email=email, otp=otp)

    # Send email again
    send_mail(
        "Your BragBoard OTP Verification (Resent)",
        f"Your NEW OTP is: {otp}",
        "yourgmail@gmail.com",
        [email],
        fail_silently=False,
    )

    request.session["otp_resend_time"] = time.time()  # store timestamp

    return redirect("verify_otp")
def land(request):
    return render(request, "accounts/land.html")

# accounts/views.py
from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from social_django.models import UserSocialAuth
import json

def social_login_success(request):
    """Handle social login success"""
    if request.user.is_authenticated:
        # Check if user needs to complete profile
        if not request.user.department or not request.user.role:
            return redirect('complete_social_profile')
        
        # Redirect based on role
        if request.user.role == 'admin':
            return redirect('/admin/')
        else:
            return redirect('dashboard')
    
    return redirect('login')

def complete_social_profile(request):
    """Complete profile for social auth users"""
    if not request.user.is_authenticated:
        return redirect('login')
    
    if request.method == 'POST':
        user = request.user
        user.department = request.POST.get('department', '')
        user.role = request.POST.get('role', 'employee')
        user.phone = request.POST.get('phone', '')
        user.job_title = request.POST.get('job_title', '')
        user.location = request.POST.get('location', '')
        user.skills = request.POST.get('skills', '')
        user.bio = request.POST.get('bio', '')
        user.save()
        
        # Redirect based on role
        if user.role == 'admin':
            return redirect('/admin/')
        else:
            return redirect('dashboard')
    
    return render(request, 'accounts/complete_profile.html', {
        'user': request.user
    })

def check_social_auth_status(request):
    """Check if user has connected social accounts"""
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Not authenticated'}, status=401)
    
    social_accounts = UserSocialAuth.objects.filter(user=request.user)
    
    connected_providers = []
    for account in social_accounts:
        connected_providers.append(account.provider)
    
    return JsonResponse({
        'has_google': 'google-oauth2' in connected_providers,
        'has_github': 'github' in connected_providers,
        'connected_providers': connected_providers
    })

def disconnect_social_account(request, provider):
    """Disconnect social account"""
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Not authenticated'}, status=401)
    
    try:
        social_account = UserSocialAuth.objects.get(
            user=request.user,
            provider=provider
        )
        social_account.delete()
        return JsonResponse({'success': f'Disconnected {provider} account'})
    except UserSocialAuth.DoesNotExist:
        return JsonResponse({'error': 'Account not found'}, status=404)
def demo(request):
     return render(request, "accounts/demo.html")  
#leaderboard
 
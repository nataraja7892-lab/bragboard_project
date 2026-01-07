from django.urls import path
from . import views

urlpatterns = [

    # ---------- Registration + OTP ----------
    path('register/', views.register_view, name='register'),
    path('verify-otp/', views.verify_otp, name='verify_otp'),

    # ---------- Login / Logout ----------
    path('login/', views.login_view, name='login'),
    path("admin-login/", views.admin_login_view, name="admin_login"),

    path('logout/', views.logout_view, name='logout'),

    # ---------- Dashboard ----------


    # ---------- Forgot Password ----------
    path('forgot-password/', views.forgot_password, name='forgot_password'),
    path('reset-password-otp/', views.reset_password_otp, name='reset_password_otp'),
    path('resend-otp/', views.resend_otp, name='resend_otp'),
    path('', views.land, name='land'),
    path('social-login-success/', views.social_login_success, name='social_login_success'),
    
    # Complete profile for social auth users
    path('complete-profile/', views.complete_social_profile, name='complete_social_profile'),
    path('demo/',views.demo,name='demo'),
]

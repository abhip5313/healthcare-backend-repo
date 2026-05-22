from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    # OTP Registration Flow (Email only)
    SendOTPView,
    VerifyEmailOTPView,
    ResendOTPView,
    CompleteRegistrationView,

    # Legacy & existing views
    RegisterView,
    LoginView,
    LogoutView,
    ProfileView,
    ChangePasswordView,
    UserListView,
    UserToggleActiveView,
    HealthCheckView,
)

urlpatterns = [
    # ── Public ──────────────────────────────────────────────────────────────
    path('health/', HealthCheckView.as_view(), name='health-check'),
    path('login/', LoginView.as_view(), name='login'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),

    # ── OTP Registration Flow (Email only) ──────────────────────────────────
    path('send-otp/', SendOTPView.as_view(), name='send-otp'),
    path('verify-email-otp/', VerifyEmailOTPView.as_view(), name='verify-email-otp'),
    path('resend-otp/', ResendOTPView.as_view(), name='resend-otp'),
    path('complete-registration/', CompleteRegistrationView.as_view(), name='complete-registration'),

    # ── Legacy Register (OTP शिवाय — Super Admin साठी) ──────────────────
    path('register/', RegisterView.as_view(), name='register'),

    # ── Protected ───────────────────────────────────────────────────────────
    path('logout/', LogoutView.as_view(), name='logout'),
    path('profile/', ProfileView.as_view(), name='profile'),
    path('change-password/', ChangePasswordView.as_view(), name='change-password'),

    # ── Super Admin ──────────────────────────────────────────────────────────
    path('users/', UserListView.as_view(), name='user-list'),
    path('users/<int:pk>/toggle-active/', UserToggleActiveView.as_view(), name='user-toggle-active'),
]
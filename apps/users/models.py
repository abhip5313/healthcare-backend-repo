from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone
from datetime import timedelta


class UserRole(models.TextChoices):
    PATIENT = 'PATIENT', 'Patient'
    DOCTOR = 'DOCTOR', 'Doctor'
    HOSPITAL_ADMIN = 'HOSPITAL_ADMIN', 'Hospital Admin'
    SUPER_ADMIN = 'SUPER_ADMIN', 'Super Admin'


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('Email is required')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', UserRole.SUPER_ADMIN)
        extra_fields.setdefault('is_verified', True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    full_name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    role = models.CharField(max_length=20, choices=UserRole.choices, default=UserRole.PATIENT)
    is_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name']

    class Meta:
        db_table = 'users'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.full_name} ({self.email}) - {self.role}'

    @property
    def is_patient(self):
        return self.role == UserRole.PATIENT

    @property
    def is_doctor(self):
        return self.role == UserRole.DOCTOR

    @property
    def is_hospital_admin(self):
        return self.role == UserRole.HOSPITAL_ADMIN

    @property
    def is_super_admin(self):
        return self.role == UserRole.SUPER_ADMIN


# ─── OTP Verification Model ───────────────────────────────────────────────────

class OTPType(models.TextChoices):
    REGISTRATION = 'REGISTRATION', 'Registration'
    LOGIN = 'LOGIN', 'Login'
    RESET = 'RESET', 'Password Reset'


class OTPVerification(models.Model):
    """
    Stores OTP records for email & phone verification.
    Used during registration to verify before account creation.
    """
    email = models.EmailField()
    phone_number = models.CharField(max_length=15, blank=True, null=True)

    email_otp = models.CharField(max_length=6, blank=True, null=True)
    phone_otp = models.CharField(max_length=6, blank=True, null=True)

    email_verified = models.BooleanField(default=False)
    phone_verified = models.BooleanField(default=False)

    otp_type = models.CharField(
        max_length=20,
        choices=OTPType.choices,
        default=OTPType.REGISTRATION
    )

    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)
    attempts = models.IntegerField(default=0)

    # Store registration data temporarily until OTP is verified
    registration_data = models.JSONField(blank=True, null=True)

    class Meta:
        db_table = 'otp_verifications'
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.expires_at:
            self.expires_at = timezone.now() + timedelta(minutes=10)
        super().save(*args, **kwargs)

    def is_expired(self):
        return timezone.now() > self.expires_at

    def is_fully_verified(self):
        """Check if all required OTPs are verified."""
        if self.phone_number:
            return self.email_verified and self.phone_verified
        return self.email_verified

    def __str__(self):
        return f"OTP for {self.email} [{self.otp_type}] - used:{self.is_used}"
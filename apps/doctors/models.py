from django.db import models
from apps.users.models import User
from apps.hospitals.models import Hospital


class AvailabilityStatus(models.TextChoices):
    AVAILABLE   = 'AVAILABLE',   'Available'
    UNAVAILABLE = 'UNAVAILABLE', 'Unavailable'
    ON_LEAVE    = 'ON_LEAVE',    'On Leave'


class DoctorStatus(models.TextChoices):
    PENDING  = 'PENDING',  'Pending'
    APPROVED = 'APPROVED', 'Approved'
    REJECTED = 'REJECTED', 'Rejected'


class Doctor(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='doctor_profile'
    )

    hospital = models.ForeignKey(
        Hospital,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='doctors'
    )

    # Professional Info
    specialization   = models.CharField(max_length=100)
    qualification    = models.CharField(max_length=255)
    experience_years = models.PositiveIntegerField(default=0)
    license_number   = models.CharField(max_length=100, unique=True)

    consultation_fee = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=0.00
    )

    # Personal
    bio = models.TextField(blank=True)

    profile_photo = models.ImageField(
        upload_to='doctors/photos/',
        null=True,
        blank=True
    )

    # NEW — signature
    signature = models.ImageField(
        upload_to='doctors/signatures/',
        null=True,
        blank=True
    )

    # Status
    status = models.CharField(
        max_length=10,
        choices=DoctorStatus.choices,
        default=DoctorStatus.PENDING
    )

    rejection_reason = models.TextField(blank=True)

    availability_status = models.CharField(
        max_length=15,
        choices=AvailabilityStatus.choices,
        default=AvailabilityStatus.AVAILABLE
    )

    # NEW — blacklist fields
    is_blacklisted = models.BooleanField(default=False)

    blacklist_reason = models.TextField(blank=True)

    blacklisted_at = models.DateTimeField(
        null=True,
        blank=True
    )

    blacklisted_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='blacklisted_doctors'
    )

    # Ratings (computed)
    average_rating = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=0.00
    )

    total_reviews = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'doctors'
        ordering = ['-created_at']

    def __str__(self):
        return f'Dr. {self.user.full_name} — {self.specialization}'

    # NEW
    @property
    def is_active(self):
        return (
            self.status == DoctorStatus.APPROVED
            and not self.is_blacklisted
        )


class DoctorSlot(models.Model):
    DAYS = [
        ('MON', 'Monday'),
        ('TUE', 'Tuesday'),
        ('WED', 'Wednesday'),
        ('THU', 'Thursday'),
        ('FRI', 'Friday'),
        ('SAT', 'Saturday'),
        ('SUN', 'Sunday'),
    ]

    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.CASCADE,
        related_name='slots'
    )

    day = models.CharField(
        max_length=3,
        choices=DAYS
    )

    start_time = models.TimeField()
    end_time   = models.TimeField()

    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'doctor_slots'
        unique_together = ['doctor', 'day', 'start_time']

    def __str__(self):
        return (
            f'{self.doctor.user.full_name} — '
            f'{self.day} {self.start_time}-{self.end_time}'
        )

class LeaveStatus(models.TextChoices):
    PENDING  = 'PENDING',  'Pending'
    APPROVED = 'APPROVED', 'Approved'
    REJECTED = 'REJECTED', 'Rejected'


class DoctorLeave(models.Model):
    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.CASCADE,
        related_name='leaves'
    )

    leave_date = models.DateField()

    reason = models.TextField(blank=True)

    status = models.CharField(
        max_length=10,
        choices=LeaveStatus.choices,
        default=LeaveStatus.PENDING
    )

    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_leaves'
    )

    rejection_reason = models.TextField(blank=True)

    applied_at  = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table       = 'doctor_leaves'
        ordering       = ['-leave_date']
        unique_together = ['doctor', 'leave_date']

    def __str__(self):
        return f'Dr. {self.doctor.user.full_name} — Leave on {self.leave_date} [{self.status}]'

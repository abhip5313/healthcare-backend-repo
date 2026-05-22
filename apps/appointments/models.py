from django.db import models
from apps.users.models import User
from apps.doctors.models import Doctor, DoctorSlot


class AppointmentStatus(models.TextChoices):
    PENDING   = 'PENDING',   'Pending'
    CONFIRMED = 'CONFIRMED', 'Confirmed'
    CANCELLED = 'CANCELLED', 'Cancelled'
    COMPLETED = 'COMPLETED', 'Completed'
    REJECTED  = 'REJECTED',  'Rejected'


class Appointment(models.Model):
    patient = models.ForeignKey(
        User, on_delete=models.CASCADE,
        related_name='appointments'
    )
    doctor = models.ForeignKey(
        Doctor, on_delete=models.CASCADE,
        related_name='appointments'
    )
    slot = models.ForeignKey(
        DoctorSlot, on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='appointments'
    )

    # Appointment details
    appointment_date = models.DateField()
    appointment_time = models.TimeField()
    reason           = models.TextField(blank=True)
    notes            = models.TextField(blank=True)  # doctor notes

    # Status
    status = models.CharField(
        max_length=10,
        choices=AppointmentStatus.choices,
        default=AppointmentStatus.PENDING
    )
    cancellation_reason = models.TextField(blank=True)

    # ── Video Consultation Fields ─────────────────────────────────────
    meeting_link      = models.URLField(blank=True, null=True)
    # Daily.co room name — needed to delete room on cancel/reschedule
    meeting_room_name = models.CharField(max_length=255, blank=True, null=True)
    # Set when patient OR doctor first joins — enables doctor's Complete button
    meeting_joined_at = models.DateTimeField(blank=True, null=True)
    # ─────────────────────────────────────────────────────────────────

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'appointments'
        ordering = ['-appointment_date', '-appointment_time']

    def __str__(self):
        return (
            f'{self.patient.full_name} → Dr.{self.doctor.user.full_name} '
            f'on {self.appointment_date} [{self.status}]'
        )

    @property
    def has_meeting(self):
        return bool(self.meeting_link)

    @property
    def meeting_was_joined(self):
        return self.meeting_joined_at is not None
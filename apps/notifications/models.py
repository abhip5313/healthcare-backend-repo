from django.db import models
from apps.users.models import User


class NotificationType(models.TextChoices):
    APPOINTMENT_CONFIRMED   = 'APPOINTMENT_CONFIRMED',   'Appointment Confirmed'
    APPOINTMENT_CANCELLED   = 'APPOINTMENT_CANCELLED',   'Appointment Cancelled'
    APPOINTMENT_RESCHEDULED = 'APPOINTMENT_RESCHEDULED', 'Appointment Rescheduled'
    MEETING_REMINDER        = 'MEETING_REMINDER',        'Meeting Reminder'
    GENERAL                 = 'GENERAL',                 'General'


class Notification(models.Model):
    user        = models.ForeignKey(
        User, on_delete=models.CASCADE,
        related_name='notifications'
    )
    # Optional — can be None for general notifications
    appointment = models.ForeignKey(
        'appointments.Appointment',
        on_delete=models.CASCADE,
        null=True, blank=True,
        related_name='notifications'
    )
    message    = models.TextField()
    notif_type = models.CharField(
        max_length=30,
        choices=NotificationType.choices,
        default=NotificationType.GENERAL,
    )
    is_read    = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'notifications'
        ordering = ['-created_at']

    def __str__(self):
        return f'[{self.notif_type}] {self.user.full_name} — {self.message[:50]}'
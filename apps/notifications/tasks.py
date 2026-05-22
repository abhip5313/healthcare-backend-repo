"""
Celery Tasks — Notifications
==============================
Two tasks:
  1. send_confirmation_email  — called immediately when doctor confirms
  2. send_meeting_reminders   — Celery Beat periodic task (runs every minute)
                                creates MEETING_REMINDER notifications 10 min before meeting

Setup (add to settings.py → see updated settings.py):
  CELERY_BROKER_URL = 'redis://localhost:6379/0'
  CELERY_BEAT_SCHEDULE = { 'meeting-reminders': { 'task': '...', 'schedule': 60 } }

Run workers:
  celery -A core worker -l info
  celery -A core beat   -l info
"""

from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
import datetime


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_confirmation_email(self, appointment_id: int, meeting_link: str):
    """
    Sends confirmation email to both patient and doctor
    after doctor confirms an appointment.
    """
    try:
        from apps.appointments.models import Appointment
        appt = Appointment.objects.select_related(
            'patient', 'doctor__user'
        ).get(pk=appointment_id)

        date_str = appt.appointment_date.strftime('%A, %d %B %Y')
        time_str = appt.appointment_time.strftime('%I:%M %p')
        link     = meeting_link or appt.meeting_link or '(link not available)'

        # ── Patient email ──────────────────────────────────────────────
        patient_subject = f'Appointment Confirmed — {date_str} at {time_str}'
        patient_body    = (
            f'Dear {appt.patient.full_name},\n\n'
            f'Your appointment with Dr. {appt.doctor.user.full_name} '
            f'({appt.doctor.specialization}) has been confirmed.\n\n'
            f'Date : {date_str}\n'
            f'Time : {time_str}\n\n'
            f'Video Consultation Link:\n{link}\n\n'
            f'Please join the meeting on time. '
            f'The link will be active at your appointment time.\n\n'
            f'Regards,\nHealthcare Platform'
        )

        # ── Doctor email ───────────────────────────────────────────────
        doctor_subject = f'Appointment with {appt.patient.full_name} — {date_str}'
        doctor_body    = (
            f'Dear Dr. {appt.doctor.user.full_name},\n\n'
            f'You have confirmed an appointment with {appt.patient.full_name}.\n\n'
            f'Date   : {date_str}\n'
            f'Time   : {time_str}\n'
            f'Reason : {appt.reason or "Not specified"}\n\n'
            f'Your Video Consultation Link:\n{link}\n\n'
            f'Regards,\nHealthcare Platform'
        )

        from_email = settings.DEFAULT_FROM_EMAIL

        send_mail(patient_subject, patient_body, from_email,
                  [appt.patient.email], fail_silently=False)
        send_mail(doctor_subject,  doctor_body,  from_email,
                  [appt.doctor.user.email], fail_silently=False)

    except Exception as exc:
        raise self.retry(exc=exc)


@shared_task
def send_meeting_reminders():
    """
    Celery Beat periodic task — runs every 60 seconds.
    Finds appointments starting in the next 10-11 minutes
    and creates MEETING_REMINDER notifications (once per appointment).
    """
    from apps.appointments.models import Appointment, AppointmentStatus
    from apps.notifications.models import Notification, NotificationType
    import datetime

    now      = timezone.now()
    # Window: 9 min 30 sec → 10 min 30 sec from now (1-min task + buffer)
    window_start = now + datetime.timedelta(minutes=9, seconds=30)
    window_end   = now + datetime.timedelta(minutes=10, seconds=30)

    # Get confirmed appointments in this time window
    upcoming = Appointment.objects.filter(
        status=AppointmentStatus.CONFIRMED,
        meeting_link__isnull=False,
    ).select_related('patient', 'doctor__user')

    reminders_created = 0

    for appt in upcoming:
        # Combine date + time into a timezone-aware datetime
        appt_naive = datetime.datetime.combine(
            appt.appointment_date, appt.appointment_time
        )
        appt_dt = timezone.make_aware(appt_naive) if timezone.is_naive(appt_naive) else appt_naive

        if not (window_start <= appt_dt <= window_end):
            continue

        msg = (
            f'Your video consultation starts in 10 minutes! '
            f'Date: {appt.appointment_date}, Time: {appt.appointment_time}. '
            f'Click "Join Meeting" on your appointment page.'
        )

        # Create notification only if one doesn't already exist for this window
        already_sent = Notification.objects.filter(
            appointment=appt,
            notif_type=NotificationType.MEETING_REMINDER,
        ).exists()

        if not already_sent:
            Notification.objects.bulk_create([
                Notification(
                    user=appt.patient,
                    appointment=appt,
                    message=msg,
                    notif_type=NotificationType.MEETING_REMINDER,
                ),
                Notification(
                    user=appt.doctor.user,
                    appointment=appt,
                    message=f'Upcoming consultation with {appt.patient.full_name} in 10 minutes.',
                    notif_type=NotificationType.MEETING_REMINDER,
                ),
            ])
            reminders_created += 2

    return f'{reminders_created} reminder notifications created.'
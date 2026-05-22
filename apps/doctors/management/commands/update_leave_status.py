"""
Management command: update_leave_status

Run this daily (e.g. via cron or Celery beat) to automatically set
doctor availability to ON_LEAVE when they have an approved leave today,
and reset it back to AVAILABLE the next day.

Usage:
    python manage.py update_leave_status
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.doctors.models import Doctor, DoctorLeave, LeaveStatus, AvailabilityStatus


class Command(BaseCommand):
    help = 'Auto-update doctor availability_status based on approved leaves for today.'

    def handle(self, *args, **options):
        today = timezone.localdate()
        self.stdout.write(f'[update_leave_status] Running for {today}')

        # 1. Set ON_LEAVE for doctors with an approved leave today
        approved_today = DoctorLeave.objects.filter(
            leave_date=today,
            status=LeaveStatus.APPROVED,
        ).select_related('doctor')

        on_leave_set = 0
        for leave in approved_today:
            doctor = leave.doctor
            if doctor.availability_status != AvailabilityStatus.ON_LEAVE:
                doctor.availability_status = AvailabilityStatus.ON_LEAVE
                doctor.save(update_fields=['availability_status'])
                on_leave_set += 1

        self.stdout.write(
            self.style.SUCCESS(f'  → Set {on_leave_set} doctor(s) to ON_LEAVE for today.')
        )

        # 2. Reset doctors who were ON_LEAVE yesterday back to AVAILABLE
        #    (only if they don't have another approved leave today)
        yesterday = today - timezone.timedelta(days=1)
        doctors_who_had_leave_yesterday = DoctorLeave.objects.filter(
            leave_date=yesterday,
            status=LeaveStatus.APPROVED,
        ).values_list('doctor_id', flat=True)

        doctors_also_on_leave_today = DoctorLeave.objects.filter(
            leave_date=today,
            status=LeaveStatus.APPROVED,
        ).values_list('doctor_id', flat=True)

        to_reset = set(doctors_who_had_leave_yesterday) - set(doctors_also_on_leave_today)
        reset_count = 0
        for doctor_id in to_reset:
            try:
                doctor = Doctor.objects.get(pk=doctor_id)
                if doctor.availability_status == AvailabilityStatus.ON_LEAVE:
                    doctor.availability_status = AvailabilityStatus.AVAILABLE
                    doctor.save(update_fields=['availability_status'])
                    reset_count += 1
            except Doctor.DoesNotExist:
                pass

        self.stdout.write(
            self.style.SUCCESS(f'  → Reset {reset_count} doctor(s) back to AVAILABLE after yesterday\'s leave.')
        )
        self.stdout.write(self.style.SUCCESS('Done.'))

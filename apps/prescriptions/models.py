from django.db import models
from apps.users.models import User
from apps.doctors.models import Doctor
from apps.appointments.models import Appointment


class Prescription(models.Model):
    appointment = models.OneToOneField(
        Appointment, on_delete=models.CASCADE,
        related_name='prescription',
        null=True, blank=True
    )
    doctor  = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name='prescriptions')
    patient = models.ForeignKey(User,   on_delete=models.CASCADE, related_name='prescriptions')

    # Prescription details
    diagnosis        = models.TextField()
    medicines        = models.JSONField(default=list)   # [{name, dosage, duration, instructions}]
    instructions     = models.TextField(blank=True)
    follow_up_date   = models.DateField(null=True, blank=True)

    # File (optional PDF upload)
    prescription_file = models.FileField(
        upload_to='prescriptions/', null=True, blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'prescriptions'
        ordering = ['-created_at']

    def __str__(self):
        return (
            f'Rx: Dr.{self.doctor.user.full_name} → '
            f'{self.patient.full_name} [{self.created_at.date()}]'
        )


class MedicalRecord(models.Model):
    RECORD_TYPES = [
        ('REPORT',      'Lab Report'),
        ('SCAN',        'Scan / X-Ray / MRI'),
        ('PRESCRIPTION','Prescription'),
        ('DISCHARGE',   'Discharge Summary'),
        ('OTHER',       'Other'),
    ]

    patient     = models.ForeignKey(User,   on_delete=models.CASCADE, related_name='medical_records')
    uploaded_by = models.ForeignKey(User,   on_delete=models.CASCADE, related_name='uploaded_records')
    doctor      = models.ForeignKey(Doctor, on_delete=models.SET_NULL, null=True, blank=True, related_name='patient_records')

    record_type  = models.CharField(max_length=20, choices=RECORD_TYPES, default='REPORT')
    title        = models.CharField(max_length=255)
    description  = models.TextField(blank=True)
    file         = models.FileField(upload_to='medical_records/')
    record_date  = models.DateField()

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'medical_records'
        ordering = ['-record_date', '-created_at']

    def __str__(self):
        return f'{self.patient.full_name} — {self.title} ({self.record_type})'
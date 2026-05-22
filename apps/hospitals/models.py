from django.db import models
from apps.users.models import User


class HospitalType(models.TextChoices):
    GENERAL         = 'GENERAL',        'General'
    MULTI_SPECIALTY = 'MULTI_SPECIALTY','Multi-Speciality'
    CLINIC          = 'CLINIC',         'Clinic'
    DIAGNOSTIC      = 'DIAGNOSTIC',     'Diagnostic'


class HospitalStatus(models.TextChoices):
    PENDING  = 'PENDING',  'Pending'
    APPROVED = 'APPROVED', 'Approved'
    REJECTED = 'REJECTED', 'Rejected'


class Hospital(models.Model):
    # Admin who registered this hospital
    admin = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='hospital',
        null=True, blank=True
    )

    # Basic Info
    hospital_name       = models.CharField(max_length=255)
    hospital_type       = models.CharField(max_length=20, choices=HospitalType.choices)
    registration_number = models.CharField(max_length=100, unique=True)
    description         = models.TextField(blank=True)

    # Contact
    email             = models.EmailField(unique=True)
    phone_number      = models.CharField(max_length=15)
    landline_number   = models.CharField(max_length=15, blank=True)
    emergency_contact = models.CharField(max_length=15, blank=True)
    website           = models.URLField(blank=True)

    # Address
    address = models.TextField()
    city    = models.CharField(max_length=100)
    state   = models.CharField(max_length=100)
    pincode = models.CharField(max_length=10)

    # Medical
    specialties = models.JSONField(default=list, blank=True)

    # Media
    logo = models.ImageField(upload_to='hospitals/logos/', null=True, blank=True)

    # Status
    status           = models.CharField(max_length=10, choices=HospitalStatus.choices, default=HospitalStatus.PENDING)
    rejection_reason = models.TextField(blank=True)

    # Blacklist
    is_blacklisted     = models.BooleanField(default=False)
    blacklist_reason   = models.TextField(blank=True)
    blacklisted_at     = models.DateTimeField(null=True, blank=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'hospitals'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.hospital_name} ({self.status})'


class HospitalDocument(models.Model):
    hospital      = models.ForeignKey(Hospital, on_delete=models.CASCADE, related_name='documents')
    document_name = models.CharField(max_length=255)
    document_file = models.FileField(upload_to='hospitals/documents/')
    uploaded_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'hospital_documents'

    def __str__(self):
        return f'{self.hospital.hospital_name} - {self.document_name}'
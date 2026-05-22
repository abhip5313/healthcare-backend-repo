from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from apps.users.models import User
from apps.doctors.models import Doctor
from apps.hospitals.models import Hospital
from apps.appointments.models import Appointment


class DoctorReview(models.Model):
    patient     = models.ForeignKey(User,    on_delete=models.CASCADE, related_name='doctor_reviews')
    doctor      = models.ForeignKey(Doctor,  on_delete=models.CASCADE, related_name='reviews')
    appointment = models.ForeignKey(Appointment, on_delete=models.SET_NULL, null=True, blank=True)

    rating  = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    review  = models.TextField(blank=True)
    is_anonymous = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table        = 'doctor_reviews'
        unique_together = ['patient', 'doctor']  # one review per doctor per patient
        ordering        = ['-created_at']

    def __str__(self):
        return f'{self.patient.full_name} → Dr.{self.doctor.user.full_name} ({self.rating}★)'

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self._update_doctor_rating()

    def delete(self, *args, **kwargs):
        super().delete(*args, **kwargs)
        self._update_doctor_rating()

    def _update_doctor_rating(self):
        """Recalculate doctor's average rating after save/delete."""
        from django.db.models import Avg, Count
        result = DoctorReview.objects.filter(
            doctor=self.doctor
        ).aggregate(avg=Avg('rating'), count=Count('id'))

        self.doctor.average_rating = result['avg'] or 0.00
        self.doctor.total_reviews  = result['count'] or 0
        self.doctor.save(update_fields=['average_rating', 'total_reviews'])


class HospitalReview(models.Model):
    patient  = models.ForeignKey(User,     on_delete=models.CASCADE, related_name='hospital_reviews')
    hospital = models.ForeignKey(Hospital, on_delete=models.CASCADE, related_name='reviews')

    rating  = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    review       = models.TextField(blank=True)
    is_anonymous = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table        = 'hospital_reviews'
        unique_together = ['patient', 'hospital']
        ordering        = ['-created_at']

    def __str__(self):
        return f'{self.patient.full_name} → {self.hospital.hospital_name} ({self.rating}★)'
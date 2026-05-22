from django.contrib import admin
from .models import DoctorReview, HospitalReview


@admin.register(DoctorReview)
class DoctorReviewAdmin(admin.ModelAdmin):
    list_display  = ['get_patient', 'get_doctor', 'rating', 'is_anonymous', 'created_at']
    list_filter   = ['rating', 'is_anonymous']
    search_fields = ['patient__full_name', 'doctor__user__full_name']
    ordering      = ['-created_at']

    def get_patient(self, obj):
        return obj.patient.full_name
    get_patient.short_description = 'Patient'

    def get_doctor(self, obj):
        return f'Dr. {obj.doctor.user.full_name}'
    get_doctor.short_description = 'Doctor'


@admin.register(HospitalReview)
class HospitalReviewAdmin(admin.ModelAdmin):
    list_display  = ['get_patient', 'hospital', 'rating', 'is_anonymous', 'created_at']
    list_filter   = ['rating', 'is_anonymous']
    search_fields = ['patient__full_name', 'hospital__hospital_name']
    ordering      = ['-created_at']

    def get_patient(self, obj):
        return obj.patient.full_name
    get_patient.short_description = 'Patient'
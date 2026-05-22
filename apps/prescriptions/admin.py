from django.contrib import admin
from .models import Prescription, MedicalRecord


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display  = ['id', 'get_doctor', 'get_patient', 'diagnosis', 'created_at']
    list_filter   = ['created_at']
    search_fields = ['doctor__user__full_name', 'patient__full_name', 'diagnosis']
    ordering      = ['-created_at']
    readonly_fields = ['created_at', 'updated_at']

    def get_doctor(self, obj):
        return f'Dr. {obj.doctor.user.full_name}'
    get_doctor.short_description = 'Doctor'

    def get_patient(self, obj):
        return obj.patient.full_name
    get_patient.short_description = 'Patient'


@admin.register(MedicalRecord)
class MedicalRecordAdmin(admin.ModelAdmin):
    list_display  = ['id', 'title', 'get_patient', 'record_type', 'record_date', 'created_at']
    list_filter   = ['record_type', 'record_date']
    search_fields = ['patient__full_name', 'title']
    ordering      = ['-record_date']

    def get_patient(self, obj):
        return obj.patient.full_name
    get_patient.short_description = 'Patient'
from django.contrib import admin
from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display  = [
        'id', 'get_patient', 'get_doctor',
        'appointment_date', 'appointment_time', 'status', 'created_at'
    ]
    list_filter   = ['status', 'appointment_date']
    search_fields = [
        'patient__full_name', 'doctor__user__full_name'
    ]
    ordering      = ['-appointment_date', '-appointment_time']
    readonly_fields = ['created_at', 'updated_at']

    def get_patient(self, obj):
        return obj.patient.full_name
    get_patient.short_description = 'Patient'

    def get_doctor(self, obj):
        return f'Dr. {obj.doctor.user.full_name}'
    get_doctor.short_description = 'Doctor'
from django.contrib import admin
from .models import Doctor, DoctorSlot


class DoctorSlotInline(admin.TabularInline):
    model  = DoctorSlot
    extra  = 0
    fields = ['day', 'start_time', 'end_time', 'is_active']


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display  = ['get_name', 'specialization', 'hospital', 'status', 'experience_years', 'created_at']
    list_filter   = ['status', 'specialization', 'availability_status']
    search_fields = ['user__full_name', 'user__email', 'specialization', 'license_number']
    ordering      = ['-created_at']
    inlines       = [DoctorSlotInline]

    def get_name(self, obj):
        return f'Dr. {obj.user.full_name}'
    get_name.short_description = 'Name'

    actions = ['approve_doctors', 'reject_doctors']

    def approve_doctors(self, request, queryset):
        queryset.update(status='APPROVED')
        self.message_user(request, f'{queryset.count()} doctor(s) approved.')
    approve_doctors.short_description = 'Approve selected doctors'

    def reject_doctors(self, request, queryset):
        queryset.update(status='REJECTED')
        self.message_user(request, f'{queryset.count()} doctor(s) rejected.')
    reject_doctors.short_description = 'Reject selected doctors'


@admin.register(DoctorSlot)
class DoctorSlotAdmin(admin.ModelAdmin):
    list_display  = ['doctor', 'day', 'start_time', 'end_time', 'is_active']
    list_filter   = ['day', 'is_active']
    search_fields = ['doctor__user__full_name']
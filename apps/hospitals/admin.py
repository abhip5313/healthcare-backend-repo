from django.contrib import admin
from .models import Hospital, HospitalDocument


class HospitalDocumentInline(admin.TabularInline):
    model  = HospitalDocument
    extra  = 0
    fields = ['document_name', 'document_file', 'uploaded_at']
    readonly_fields = ['uploaded_at']


@admin.register(Hospital)
class HospitalAdmin(admin.ModelAdmin):
    list_display   = ['hospital_name', 'hospital_type', 'city', 'state', 'status', 'created_at']
    list_filter    = ['status', 'hospital_type', 'city', 'state']
    search_fields  = ['hospital_name', 'email', 'registration_number', 'city']
    ordering       = ['-created_at']
    readonly_fields = ['created_at', 'updated_at']
    inlines        = [HospitalDocumentInline]

    fieldsets = (
        ('Basic Info', {
            'fields': ('hospital_name', 'hospital_type', 'registration_number', 'description', 'admin')
        }),
        ('Contact', {
            'fields': ('email', 'phone_number', 'landline_number', 'emergency_contact', 'website')
        }),
        ('Address', {
            'fields': ('address', 'city', 'state', 'pincode')
        }),
        ('Medical', {
            'fields': ('specialties', 'logo')
        }),
        ('Status', {
            'fields': ('status', 'rejection_reason')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at')
        }),
    )

    actions = ['approve_hospitals', 'reject_hospitals']

    def approve_hospitals(self, request, queryset):
        queryset.update(status='APPROVED')
        self.message_user(request, f'{queryset.count()} hospital(s) approved.')
    approve_hospitals.short_description = 'Approve selected hospitals'

    def reject_hospitals(self, request, queryset):
        queryset.update(status='REJECTED')
        self.message_user(request, f'{queryset.count()} hospital(s) rejected.')
    reject_hospitals.short_description = 'Reject selected hospitals'


@admin.register(HospitalDocument)
class HospitalDocumentAdmin(admin.ModelAdmin):
    list_display  = ['hospital', 'document_name', 'uploaded_at']
    search_fields = ['hospital__hospital_name', 'document_name']
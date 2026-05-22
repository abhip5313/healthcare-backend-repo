from rest_framework.permissions import BasePermission
from apps.users.models import UserRole


class IsHospitalAdminOwner(BasePermission):
    """Allow only the Hospital Admin who owns this hospital."""
    message = 'You are not the admin of this hospital.'

    def has_object_permission(self, request, view, obj):
        return (
            request.user.is_authenticated and
            request.user.role == UserRole.HOSPITAL_ADMIN and
            obj.admin == request.user
        )


class IsApprovedHospitalAdmin(BasePermission):
    """Hospital Admin whose hospital is APPROVED."""
    message = 'Your hospital is not approved yet.'

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.role != UserRole.HOSPITAL_ADMIN:
            return False
        try:
            return request.user.hospital.is_approved
        except Exception:
            return False
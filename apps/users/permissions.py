from rest_framework.permissions import BasePermission
from .models import UserRole


class IsSuperAdmin(BasePermission):
    """Only Platform Super Admins can access."""
    message = 'Access restricted to Super Admins only.'

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and
            request.user.role == UserRole.SUPER_ADMIN
        )


class IsHospitalAdmin(BasePermission):
    """Only Hospital Admins can access."""
    message = 'Access restricted to Hospital Admins only.'

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and
            request.user.role == UserRole.HOSPITAL_ADMIN
        )


class IsDoctor(BasePermission):
    """Only Doctors can access."""
    message = 'Access restricted to Doctors only.'

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and
            request.user.role == UserRole.DOCTOR
        )


class IsPatient(BasePermission):
    """Only Patients can access."""
    message = 'Access restricted to Patients only.'

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and
            request.user.role == UserRole.PATIENT
        )


class IsSuperAdminOrHospitalAdmin(BasePermission):
    """Super Admin or Hospital Admin can access."""
    message = 'Access restricted to Super Admins or Hospital Admins.'

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and
            request.user.role in [UserRole.SUPER_ADMIN, UserRole.HOSPITAL_ADMIN]
        )


class IsDoctorOrHospitalAdmin(BasePermission):
    """Doctor or Hospital Admin can access."""
    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and
            request.user.role in [UserRole.DOCTOR, UserRole.HOSPITAL_ADMIN]
        )


class IsOwnerOrSuperAdmin(BasePermission):
    """Object owner or Super Admin can access."""
    def has_object_permission(self, request, view, obj):
        return (
            request.user.is_authenticated and
            (obj == request.user or request.user.role == UserRole.SUPER_ADMIN)
        )

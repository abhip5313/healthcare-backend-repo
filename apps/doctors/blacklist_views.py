from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status, generics
from apps.users.permissions import IsHospitalAdmin
from .models import Doctor, DoctorStatus
from .serializers import DoctorListSerializer


class DoctorBlacklistView(APIView):
    """
    POST /api/v1/doctors/<id>/blacklist/
    Hospital Admin blacklists a doctor under their hospital.
    """
    permission_classes = [IsAuthenticated, IsHospitalAdmin]

    def post(self, request, pk):
        # Hospital must exist
        if not hasattr(request.user, 'hospital'):
            return Response({
                'success': False,
                'message': 'You do not have a registered hospital.'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            doctor = Doctor.objects.get(
                pk=pk,
                hospital=request.user.hospital
            )
        except Doctor.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Doctor not found under your hospital.'
            }, status=status.HTTP_404_NOT_FOUND)

        if doctor.is_blacklisted:
            return Response({
                'success': False,
                'message': f'Dr. {doctor.user.full_name} is already blacklisted.'
            }, status=status.HTTP_400_BAD_REQUEST)

        reason = request.data.get('reason', '').strip()
        if not reason:
            return Response({
                'success': False,
                'message': 'Blacklist reason is required.'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Blacklist
        doctor.is_blacklisted   = True
        doctor.blacklist_reason = reason
        doctor.blacklisted_at   = timezone.now()
        doctor.blacklisted_by   = request.user
        # Also make unavailable
        doctor.availability_status = 'UNAVAILABLE'
        doctor.save()

        # Deactivate user account
        doctor.user.is_active = False
        doctor.user.save()

        return Response({
            'success': True,
            'message': f'Dr. {doctor.user.full_name} has been blacklisted.',
            'data': {
                'id':               doctor.id,
                'name':             doctor.user.full_name,
                'is_blacklisted':   doctor.is_blacklisted,
                'blacklist_reason': doctor.blacklist_reason,
                'blacklisted_at':   doctor.blacklisted_at,
            }
        })


class DoctorUnblacklistView(APIView):
    """
    POST /api/v1/doctors/<id>/unblacklist/
    Hospital Admin removes blacklist — doctor becomes active again.
    """
    permission_classes = [IsAuthenticated, IsHospitalAdmin]

    def post(self, request, pk):
        if not hasattr(request.user, 'hospital'):
            return Response({
                'success': False,
                'message': 'You do not have a registered hospital.'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            doctor = Doctor.objects.get(
                pk=pk,
                hospital=request.user.hospital
            )
        except Doctor.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Doctor not found under your hospital.'
            }, status=status.HTTP_404_NOT_FOUND)

        if not doctor.is_blacklisted:
            return Response({
                'success': False,
                'message': f'Dr. {doctor.user.full_name} is not blacklisted.'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Remove blacklist
        doctor.is_blacklisted      = False
        doctor.blacklist_reason    = ''
        doctor.blacklisted_at      = None
        doctor.blacklisted_by      = None
        doctor.availability_status = 'AVAILABLE'
        doctor.save()

        # Reactivate user account
        doctor.user.is_active = True
        doctor.user.save()

        return Response({
            'success': True,
            'message': f'Dr. {doctor.user.full_name} has been unblacklisted. Account restored.',
            'data': {
                'id':             doctor.id,
                'name':           doctor.user.full_name,
                'is_blacklisted': doctor.is_blacklisted,
            }
        })


class HospitalDoctorManagementView(generics.ListAPIView):
    """
    GET /api/v1/doctors/manage/
    Hospital Admin — full doctor list with blacklist status.
    Tabs: all | active | blacklisted | pending
    """
    serializer_class   = DoctorListSerializer
    permission_classes = [IsAuthenticated, IsHospitalAdmin]

    def get_queryset(self):
        if not hasattr(self.request.user, 'hospital'):
            return Doctor.objects.none()

        tab = self.request.query_params.get('tab', 'all')
        qs  = Doctor.objects.filter(
            hospital=self.request.user.hospital
        ).select_related('user', 'hospital')

        if tab == 'active':
            qs = qs.filter(status='APPROVED', is_blacklisted=False)
        elif tab == 'blacklisted':
            qs = qs.filter(is_blacklisted=True)
        elif tab == 'pending':
            qs = qs.filter(status='PENDING')
        elif tab == 'rejected':
            qs = qs.filter(status='REJECTED')

        return qs

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()

        # Count per tab
        base = Doctor.objects.filter(
            hospital=request.user.hospital
        ) if hasattr(request.user, 'hospital') else Doctor.objects.none()

        counts = {
            'all':         base.count(),
            'active':      base.filter(status='APPROVED', is_blacklisted=False).count(),
            'blacklisted': base.filter(is_blacklisted=True).count(),
            'pending':     base.filter(status='PENDING').count(),
            'rejected':    base.filter(status='REJECTED').count(),
        }

        serializer = self.get_serializer(
            queryset, many=True, context={'request': request}
        )
        return Response({
            'success': True,
            'counts':  counts,
            'data':    serializer.data
        })
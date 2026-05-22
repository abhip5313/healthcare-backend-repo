from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone

from apps.users.permissions import IsDoctor, IsHospitalAdmin
from .models import Doctor, DoctorLeave, LeaveStatus, AvailabilityStatus
from .serializers import DoctorLeaveSerializer, DoctorLeaveCreateSerializer


# ── 1. Doctor — Apply & List Own Leaves ────────────────────────────────────
class DoctorLeaveView(APIView):
    """
    GET  /api/v1/doctors/leaves/   → Doctor sees own leave requests
    POST /api/v1/doctors/leaves/   → Doctor applies for a leave
    """
    permission_classes = [IsAuthenticated, IsDoctor]

    def get(self, request):
        try:
            doctor = request.user.doctor_profile
        except Exception:
            return Response({'success': False, 'message': 'Doctor profile not found.'},
                            status=status.HTTP_404_NOT_FOUND)

        leaves = DoctorLeave.objects.filter(doctor=doctor).order_by('-leave_date')
        return Response({
            'success': True,
            'data': DoctorLeaveSerializer(leaves, many=True).data,
        })

    def post(self, request):
        try:
            doctor = request.user.doctor_profile
        except Exception:
            return Response({'success': False, 'message': 'Doctor profile not found.'},
                            status=status.HTTP_404_NOT_FOUND)

        serializer = DoctorLeaveCreateSerializer(
            data=request.data,
            context={'doctor': doctor}
        )
        serializer.is_valid(raise_exception=True)
        leave = serializer.save(doctor=doctor)

        return Response({
            'success': True,
            'message': 'Leave request submitted. Awaiting hospital admin approval.',
            'data': DoctorLeaveSerializer(leave).data,
        }, status=status.HTTP_201_CREATED)


# ── 2. Doctor — Cancel/Delete Pending Leave ────────────────────────────────
class DoctorLeaveDeleteView(APIView):
    """
    DELETE /api/v1/doctors/leaves/<id>/   → Doctor cancels a pending leave
    """
    permission_classes = [IsAuthenticated, IsDoctor]

    def delete(self, request, pk):
        try:
            doctor = request.user.doctor_profile
        except Exception:
            return Response({'success': False, 'message': 'Doctor profile not found.'},
                            status=status.HTTP_404_NOT_FOUND)

        try:
            leave = DoctorLeave.objects.get(pk=pk, doctor=doctor)
        except DoctorLeave.DoesNotExist:
            return Response({'success': False, 'message': 'Leave not found.'},
                            status=status.HTTP_404_NOT_FOUND)

        if leave.status != LeaveStatus.PENDING:
            return Response({
                'success': False,
                'message': 'Only pending leave requests can be cancelled.'
            }, status=status.HTTP_400_BAD_REQUEST)

        leave.delete()
        return Response({'success': True, 'message': 'Leave request cancelled.'})


# ── 3. Hospital Admin — List All Leaves ────────────────────────────────────
class AdminLeaveListView(APIView):
    """
    GET /api/v1/doctors/admin/leaves/
    """
    permission_classes = [IsAuthenticated, IsHospitalAdmin]

    def get(self, request):
        # request.user.hospital → Hospital object (related_name='hospital')
        if not hasattr(request.user, 'hospital'):
            return Response({'success': False, 'message': 'Hospital not found.'},
                            status=status.HTTP_404_NOT_FOUND)

        hospital = request.user.hospital
        status_filter = request.query_params.get('status', None)

        leaves = DoctorLeave.objects.filter(
            doctor__hospital=hospital
        ).select_related('doctor__user', 'reviewed_by').order_by('-leave_date')

        if status_filter:
            leaves = leaves.filter(status=status_filter.upper())

        return Response({
            'success': True,
            'data': DoctorLeaveSerializer(leaves, many=True).data,
        })


# ── 4. Hospital Admin — Approve / Reject a Leave ──────────────────────────
class AdminLeaveActionView(APIView):
    """
    POST /api/v1/doctors/admin/leaves/<id>/action/
    Body: { "action": "approve" | "reject", "rejection_reason": "..." }
    """
    permission_classes = [IsAuthenticated, IsHospitalAdmin]

    def post(self, request, pk):
        if not hasattr(request.user, 'hospital'):
            return Response({'success': False, 'message': 'Hospital not found.'},
                            status=status.HTTP_404_NOT_FOUND)

        hospital = request.user.hospital

        try:
            leave = DoctorLeave.objects.get(pk=pk, doctor__hospital=hospital)
        except DoctorLeave.DoesNotExist:
            return Response({'success': False, 'message': 'Leave not found.'},
                            status=status.HTTP_404_NOT_FOUND)

        if leave.status != LeaveStatus.PENDING:
            return Response({
                'success': False,
                'message': 'This leave has already been reviewed.'
            }, status=status.HTTP_400_BAD_REQUEST)

        action = request.data.get('action', '').lower()
        if action not in ('approve', 'reject'):
            return Response({
                'success': False,
                'message': 'action must be "approve" or "reject".'
            }, status=status.HTTP_400_BAD_REQUEST)

        if action == 'reject':
            rejection_reason = request.data.get('rejection_reason', '').strip()
            if not rejection_reason:
                return Response({
                    'success': False,
                    'message': 'rejection_reason is required when rejecting.'
                }, status=status.HTTP_400_BAD_REQUEST)
            leave.status           = LeaveStatus.REJECTED
            leave.rejection_reason = rejection_reason
        else:
            leave.status = LeaveStatus.APPROVED

        leave.reviewed_by = request.user
        leave.reviewed_at = timezone.now()
        leave.save()

        # Auto-set ON_LEAVE if approved leave date is today
        if action == 'approve':
            today = timezone.localdate()
            if leave.leave_date == today:
                doctor = leave.doctor
                doctor.availability_status = AvailabilityStatus.ON_LEAVE
                doctor.save(update_fields=['availability_status'])

        return Response({
            'success': True,
            'message': f'Leave {action}d successfully.',
            'data': DoctorLeaveSerializer(leave).data,
        })
from rest_framework import generics, status, filters
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend

from apps.users.permissions import IsSuperAdmin, IsHospitalAdmin, IsDoctor
from .models import Doctor, DoctorSlot, DoctorStatus
from .serializers import (
    DoctorRegisterSerializer,
    DoctorUpdateSerializer,
    DoctorListSerializer,
    DoctorDetailSerializer,
    DoctorApproveRejectSerializer,
    DoctorSlotSerializer,
    DoctorSlotCreateSerializer,
)


# ── 1. Doctor Register ──────────────────────────────────────────────────────
class DoctorRegisterView(generics.CreateAPIView):
    """
    POST /api/v1/doctors/register/
    Doctor registers their profile.
    """
    serializer_class   = DoctorRegisterSerializer
    permission_classes = [IsAuthenticated, IsDoctor]
    parser_classes     = [MultiPartParser, FormParser, JSONParser]

    def create(self, request, *args, **kwargs):
        if hasattr(request.user, 'doctor_profile'):
            return Response({
                'success': False,
                'message': 'You have already registered a doctor profile.'
            }, status=status.HTTP_400_BAD_REQUEST)

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        doctor = serializer.save()

        return Response({
            'success': True,
            'message': 'Doctor profile registered. Awaiting hospital admin approval.',
            'data': DoctorDetailSerializer(doctor, context={'request': request}).data
        }, status=status.HTTP_201_CREATED)


# ── 2. My Doctor Profile ────────────────────────────────────────────────────
class MyDoctorProfileView(generics.RetrieveUpdateAPIView):
    """
    GET   /api/v1/doctors/my-profile/
    PATCH /api/v1/doctors/my-profile/
    """
    permission_classes = [IsAuthenticated, IsDoctor]
    parser_classes     = [MultiPartParser, FormParser, JSONParser]

    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return DoctorUpdateSerializer
        return DoctorDetailSerializer

    def get_object(self):
        try:
            return self.request.user.doctor_profile
        except Exception:
            return None

    def retrieve(self, request, *args, **kwargs):
        doctor = self.get_object()
        if not doctor:
            return Response({
                'success': False,
                'message': 'Doctor profile not found. Please register first.'
            }, status=status.HTTP_404_NOT_FOUND)
        return Response({
            'success': True,
            'data': DoctorDetailSerializer(doctor, context={'request': request}).data
        })

    def update(self, request, *args, **kwargs):
        doctor = self.get_object()
        if not doctor:
            return Response({'success': False, 'message': 'Doctor profile not found.'},
                            status=status.HTTP_404_NOT_FOUND)
        serializer = DoctorUpdateSerializer(doctor, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({
            'success': True,
            'message': 'Profile updated.',
            'data': DoctorDetailSerializer(doctor, context={'request': request}).data
        })


# ── 3. Doctor List / Search (Public) ───────────────────────────────────────
class DoctorListView(generics.ListAPIView):
    """
    GET /api/v1/doctors/
    Search and filter approved doctors.
    """
    serializer_class   = DoctorListSerializer
    permission_classes = [AllowAny]
    filter_backends    = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields   = ['specialization', 'availability_status', 'hospital__city']
    search_fields      = ['specialization', 'user__full_name', 'hospital__hospital_name', 'hospital__city']
    ordering_fields    = ['experience_years', 'consultation_fee', 'average_rating']

    def get_queryset(self):
        qs = Doctor.objects.filter(status=DoctorStatus.APPROVED).select_related('user', 'hospital')

        # Extra filters from query params
        min_exp  = self.request.query_params.get('min_experience')
        max_fee  = self.request.query_params.get('max_fee')
        min_rating = self.request.query_params.get('min_rating')

        if min_exp:
            qs = qs.filter(experience_years__gte=min_exp)
        if max_fee:
            qs = qs.filter(consultation_fee__lte=max_fee)
        if min_rating:
            qs = qs.filter(average_rating__gte=min_rating)

        return qs

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page     = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True, context={'request': request})
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True, context={'request': request})
        return Response({'success': True, 'count': queryset.count(), 'data': serializer.data})


# ── 4. Doctor Detail (Public) ───────────────────────────────────────────────
class DoctorDetailView(generics.RetrieveAPIView):
    """
    GET /api/v1/doctors/<id>/
    """
    serializer_class   = DoctorDetailSerializer
    permission_classes = [AllowAny]
    queryset           = Doctor.objects.filter(status=DoctorStatus.APPROVED).select_related('user', 'hospital')

    def retrieve(self, request, *args, **kwargs):
        instance   = self.get_object()
        serializer = self.get_serializer(instance, context={'request': request})
        return Response({'success': True, 'data': serializer.data})


# ── 5. Hospital Admin — Approve/Reject Doctor ───────────────────────────────
class DoctorApproveRejectView(APIView):
    """
    POST /api/v1/doctors/<id>/approve-reject/
    Hospital Admin approves or rejects a doctor under their hospital.
    """
    permission_classes = [IsAuthenticated, IsHospitalAdmin]

    def post(self, request, pk):
        try:
            doctor = Doctor.objects.get(pk=pk)
        except Doctor.DoesNotExist:
            return Response({'success': False, 'message': 'Doctor not found.'}, status=status.HTTP_404_NOT_FOUND)

        # Hospital Admin can only manage doctors in their hospital
        if not hasattr(request.user, 'hospital') or doctor.hospital != request.user.hospital:
            return Response({'success': False, 'message': 'You can only manage doctors in your hospital.'},
                            status=status.HTTP_403_FORBIDDEN)

        serializer = DoctorApproveRejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        action = serializer.validated_data['action']
        if action == 'approve':
            doctor.status = DoctorStatus.APPROVED
            doctor.rejection_reason = ''
            # Also verify the user account
            doctor.user.is_verified = True
            doctor.user.save()
            message = f'Dr. {doctor.user.full_name} approved.'
        else:
            doctor.status = DoctorStatus.REJECTED
            doctor.rejection_reason = serializer.validated_data.get('rejection_reason', '')
            message = f'Dr. {doctor.user.full_name} rejected.'

        doctor.save()
        return Response({
            'success': True,
            'message': message,
            'data': DoctorDetailSerializer(doctor, context={'request': request}).data
        })


# ── 6. Hospital Admin — List Doctors in Hospital ────────────────────────────
class HospitalDoctorListView(generics.ListAPIView):
    """
    GET /api/v1/doctors/hospital-doctors/
    Hospital Admin sees all doctors under their hospital.
    """
    serializer_class   = DoctorListSerializer
    permission_classes = [IsAuthenticated, IsHospitalAdmin]

    def get_queryset(self):
        if not hasattr(self.request.user, 'hospital'):
            return Doctor.objects.none()
        return Doctor.objects.filter(
            hospital=self.request.user.hospital
        ).select_related('user', 'hospital')

    def list(self, request, *args, **kwargs):
        queryset   = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True, context={'request': request})
        return Response({
            'success': True,
            'count': queryset.count(),
            'data': serializer.data
        })


# ── 7. Doctor Slots ─────────────────────────────────────────────────────────
class DoctorSlotView(generics.ListCreateAPIView):
    """
    GET  /api/v1/doctors/slots/         — Doctor sees own slots
    POST /api/v1/doctors/slots/         — Doctor adds a slot
    """
    permission_classes = [IsAuthenticated, IsDoctor]

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return DoctorSlotCreateSerializer
        return DoctorSlotSerializer

    def get_queryset(self):
        try:
            return DoctorSlot.objects.filter(doctor=self.request.user.doctor_profile)
        except Exception:
            return DoctorSlot.objects.none()

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        try:
            ctx['doctor'] = self.request.user.doctor_profile
        except Exception:
            ctx['doctor'] = None
        return ctx

    def create(self, request, *args, **kwargs):
        try:
            doctor = request.user.doctor_profile
        except Exception:
            return Response({'success': False, 'message': 'Register as a doctor first.'},
                            status=status.HTTP_400_BAD_REQUEST)

        serializer = DoctorSlotCreateSerializer(
            data=request.data, context={'request': request, 'doctor': doctor}
        )
        serializer.is_valid(raise_exception=True)
        slot = serializer.save(doctor=doctor)
        return Response({
            'success': True,
            'message': 'Slot added.',
            'data': DoctorSlotSerializer(slot).data
        }, status=status.HTTP_201_CREATED)

    def list(self, request, *args, **kwargs):
        queryset   = self.get_queryset()
        serializer = DoctorSlotSerializer(queryset, many=True)
        return Response({'success': True, 'data': serializer.data})


# ── 8. Delete Slot ──────────────────────────────────────────────────────────
class DoctorSlotDeleteView(generics.DestroyAPIView):
    """
    DELETE /api/v1/doctors/slots/<id>/
    """
    permission_classes = [IsAuthenticated, IsDoctor]

    def get_queryset(self):
        try:
            return DoctorSlot.objects.filter(doctor=self.request.user.doctor_profile)
        except Exception:
            return DoctorSlot.objects.none()

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.delete()
        return Response({'success': True, 'message': 'Slot deleted.'})


# ── 9. Pending Doctors (Hospital Admin) ────────────────────────────────────
class PendingDoctorListView(generics.ListAPIView):
    """
    GET /api/v1/doctors/pending/
    Hospital Admin sees pending doctor registrations.
    """
    serializer_class   = DoctorListSerializer
    permission_classes = [IsAuthenticated, IsHospitalAdmin]

    def get_queryset(self):
        if not hasattr(self.request.user, 'hospital'):
            return Doctor.objects.none()
        return Doctor.objects.filter(
            hospital=self.request.user.hospital,
            status=DoctorStatus.PENDING
        ).select_related('user', 'hospital')

    def list(self, request, *args, **kwargs):
        queryset   = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True, context={'request': request})
        return Response({'success': True, 'count': queryset.count(), 'data': serializer.data})


# ── 10. Doctor Stats (Super Admin) ─────────────────────────────────────────
class DoctorStatsView(APIView):
    """
    GET /api/v1/doctors/stats/
    """
    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def get(self, request):
        return Response({
            'success': True,
            'data': {
                'total':    Doctor.objects.count(),
                'pending':  Doctor.objects.filter(status=DoctorStatus.PENDING).count(),
                'approved': Doctor.objects.filter(status=DoctorStatus.APPROVED).count(),
                'rejected': Doctor.objects.filter(status=DoctorStatus.REJECTED).count(),
            }
        })


# ── Doctor Signature Upload ─────────────────────────────────────────────────
class DoctorSignatureUploadView(APIView):
    """
    POST /api/v1/doctors/upload-signature/   → upload / replace signature
    DELETE /api/v1/doctors/upload-signature/ → remove signature
    """
    permission_classes = [IsAuthenticated, IsDoctor]
    parser_classes     = [MultiPartParser, FormParser]

    def get_doctor(self, request):
        try:
            return request.user.doctor_profile
        except Exception:
            return None

    def post(self, request):
        doctor = self.get_doctor(request)
        if not doctor:
            return Response(
                {'success': False, 'message': 'Doctor profile not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

        signature_file = request.FILES.get('signature')
        if not signature_file:
            return Response(
                {'success': False, 'message': 'No signature file provided.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Delete old signature file from storage
        if doctor.signature:
            try:
                doctor.signature.delete(save=False)
            except Exception:
                pass

        doctor.signature = signature_file
        doctor.save(update_fields=['signature'])

        signature_url = request.build_absolute_uri(doctor.signature.url)
        return Response({
            'success': True,
            'message': 'Signature uploaded successfully.',
            'signature_url': signature_url,
        })

    def delete(self, request):
        doctor = self.get_doctor(request)
        if not doctor:
            return Response(
                {'success': False, 'message': 'Doctor profile not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

        if doctor.signature:
            try:
                doctor.signature.delete(save=False)
            except Exception:
                pass
            doctor.signature = None
            doctor.save(update_fields=['signature'])

        return Response({'success': True, 'message': 'Signature removed.'})
# ── 3. Doctor List / Search (Public) ───────────────────────────────────────
class DoctorListView(generics.ListAPIView):
    """
    GET /api/v1/doctors/
    Search and filter approved doctors.
    """

    serializer_class   = DoctorListSerializer
    permission_classes = [AllowAny]

    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter
    ]

    filterset_fields = [
        'specialization',
        'availability_status',
        'hospital__city'
    ]

    search_fields = [
        'specialization',
        'user__full_name',
        'hospital__hospital_name',
        'hospital__city'
    ]

    ordering_fields = [
        'experience_years',
        'consultation_fee',
        'average_rating'
    ]

    def get_queryset(self):

        # UPDATED — hide blacklisted doctors
        qs = Doctor.objects.filter(
            status=DoctorStatus.APPROVED,
            is_blacklisted=False
        ).select_related('user', 'hospital')

        # Extra filters
        min_exp    = self.request.query_params.get('min_experience')
        max_fee    = self.request.query_params.get('max_fee')
        min_rating = self.request.query_params.get('min_rating')

        if min_exp:
            qs = qs.filter(experience_years__gte=min_exp)

        if max_fee:
            qs = qs.filter(consultation_fee__lte=max_fee)

        if min_rating:
            qs = qs.filter(average_rating__gte=min_rating)

        return qs

    def list(self, request, *args, **kwargs):

        queryset = self.filter_queryset(self.get_queryset())

        page = self.paginate_queryset(queryset)

        if page is not None:
            serializer = self.get_serializer(
                page,
                many=True,
                context={'request': request}
            )

            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(
            queryset,
            many=True,
            context={'request': request}
        )

        return Response({
            'success': True,
            'count': queryset.count(),
            'data': serializer.data
        })


# ── 4. Doctor Detail (Public) ───────────────────────────────────────────────
class DoctorDetailView(generics.RetrieveAPIView):
    """
    GET /api/v1/doctors/<id>/
    """

    serializer_class   = DoctorDetailSerializer
    permission_classes = [AllowAny]

    # UPDATED — hide blacklisted doctors
    queryset = Doctor.objects.filter(
        status=DoctorStatus.APPROVED,
        is_blacklisted=False
    ).select_related('user', 'hospital')

    def retrieve(self, request, *args, **kwargs):

        instance = self.get_object()

        serializer = self.get_serializer(
            instance,
            context={'request': request}
        )

        return Response({
            'success': True,
            'data': serializer.data
        })


# ── NEW: Blacklist Doctor ───────────────────────────────────────────────────
class DoctorBlacklistView(APIView):
    """
    POST /api/v1/doctors/<id>/blacklist/
    Hospital Admin blacklists a doctor under their hospital.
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

        # Make unavailable
        doctor.availability_status = 'UNAVAILABLE'

        doctor.save()

        # Disable login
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


# ── NEW: Unblacklist Doctor ────────────────────────────────────────────────
class DoctorUnblacklistView(APIView):
    """
    POST /api/v1/doctors/<id>/unblacklist/
    Hospital Admin removes blacklist.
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

        # Reactivate login
        doctor.user.is_active = True
        doctor.user.save()

        return Response({
            'success': True,
            'message': f'Dr. {doctor.user.full_name} has been unblacklisted.',

            'data': {
                'id':             doctor.id,
                'name':           doctor.user.full_name,
                'is_blacklisted': doctor.is_blacklisted,
            }
        })


# ── NEW: Hospital Doctor Management ────────────────────────────────────────
class HospitalDoctorManagementView(generics.ListAPIView):
    """
    GET /api/v1/doctors/manage/

    Tabs:
    all | active | blacklisted | pending | rejected
    """

    serializer_class   = DoctorListSerializer
    permission_classes = [IsAuthenticated, IsHospitalAdmin]

    def get_queryset(self):

        if not hasattr(self.request.user, 'hospital'):
            return Doctor.objects.none()

        tab = self.request.query_params.get('tab', 'all')

        qs = Doctor.objects.filter(
            hospital=self.request.user.hospital
        ).select_related('user', 'hospital')

        if tab == 'active':
            qs = qs.filter(
                status='APPROVED',
                is_blacklisted=False
            )

        elif tab == 'blacklisted':
            qs = qs.filter(is_blacklisted=True)

        elif tab == 'pending':
            qs = qs.filter(status='PENDING')

        elif tab == 'rejected':
            qs = qs.filter(status='REJECTED')

        return qs

    def list(self, request, *args, **kwargs):

        queryset = self.get_queryset()

        base = (
            Doctor.objects.filter(hospital=request.user.hospital)
            if hasattr(request.user, 'hospital')
            else Doctor.objects.none()
        )

        counts = {
            'all':         base.count(),

            'active':      base.filter(
                                status='APPROVED',
                                is_blacklisted=False
                             ).count(),

            'blacklisted': base.filter(
                                is_blacklisted=True
                             ).count(),

            'pending':     base.filter(
                                status='PENDING'
                             ).count(),

            'rejected':    base.filter(
                                status='REJECTED'
                             ).count(),
        }

        serializer = self.get_serializer(
            queryset,
            many=True,
            context={'request': request}
        )

        return Response({
            'success': True,
            'counts': counts,
            'data': serializer.data
        })
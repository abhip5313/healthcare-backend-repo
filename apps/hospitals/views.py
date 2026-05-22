from rest_framework import generics, status, filters
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.pagination import PageNumberPagination

from apps.users.permissions import IsSuperAdmin, IsHospitalAdmin
from .models import Hospital, HospitalDocument, HospitalStatus
from .serializers import (
    HospitalSerializer,
    HospitalRegisterSerializer,
    HospitalUpdateSerializer,
    HospitalListSerializer,
    HospitalApproveRejectSerializer,
    HospitalDocumentUploadSerializer,
)



class DynamicPageSizePagination(PageNumberPagination):
    """Allows client to pass ?page_size=N (max 1000) to override default."""
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 1000

# ── 1. Register Hospital ────────────────────────────────────────────────────
class HospitalRegisterView(generics.CreateAPIView):
    """
    POST /api/v1/hospitals/register/
    Hospital Admin registers their hospital. Status starts as PENDING.
    """
    serializer_class = HospitalRegisterSerializer
    permission_classes = [IsAuthenticated, IsHospitalAdmin]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def create(self, request, *args, **kwargs):
        # One admin can only have one hospital
        if hasattr(request.user, 'hospital'):
            return Response({
                'success': False,
                'message': 'You have already registered a hospital.'
            }, status=status.HTTP_400_BAD_REQUEST)

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        hospital = serializer.save()

        return Response({
            'success': True,
            'message': 'Hospital registered successfully. Awaiting Super Admin approval.',
            'data': HospitalSerializer(hospital, context={'request': request}).data
        }, status=status.HTTP_201_CREATED)


# ── 2. List All Hospitals (public + filtered) ───────────────────────────────
class HospitalListView(generics.ListAPIView):
    """
    GET /api/v1/hospitals/
    Public: list approved hospitals.
    Super Admin: sees all hospitals with any status.
    """
    serializer_class = HospitalListSerializer
    permission_classes = [AllowAny]
    pagination_class = DynamicPageSizePagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['hospital_type', 'city', 'state', 'status']
    search_fields    = ['hospital_name', 'city', 'state', 'specialties']
    ordering_fields  = ['hospital_name', 'created_at', 'city']

    def get_queryset(self):
        user = self.request.user
        # Super Admin sees all
        if user.is_authenticated and user.is_super_admin:
            return Hospital.objects.all()
        # Everyone else sees only APPROVED
        return Hospital.objects.filter(status=HospitalStatus.APPROVED)

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True, context={'request': request})
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True, context={'request': request})
        return Response({'success': True, 'count': queryset.count(), 'data': serializer.data})


# ── 3. Hospital Detail ──────────────────────────────────────────────────────
class HospitalDetailView(generics.RetrieveAPIView):
    """
    GET /api/v1/hospitals/<id>/
    Anyone can view approved hospitals. Super Admin can view all.
    """
    serializer_class = HospitalSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        user = self.request.user
        if user.is_authenticated and user.is_super_admin:
            return Hospital.objects.all()
        return Hospital.objects.filter(status=HospitalStatus.APPROVED)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, context={'request': request})
        return Response({'success': True, 'data': serializer.data})


# ── 4. My Hospital (Hospital Admin) ────────────────────────────────────────
class MyHospitalView(generics.RetrieveUpdateAPIView):
    """
    GET   /api/v1/hospitals/my-hospital/  — Hospital Admin views own hospital
    PATCH /api/v1/hospitals/my-hospital/  — Hospital Admin updates own hospital
    """
    permission_classes = [IsAuthenticated, IsHospitalAdmin]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return HospitalUpdateSerializer
        return HospitalSerializer

    def get_object(self):
        if not hasattr(self.request.user, 'hospital'):
            return None
        return self.request.user.hospital

    def retrieve(self, request, *args, **kwargs):
        hospital = self.get_object()
        if not hospital:
            return Response({
                'success': False,
                'message': 'You have not registered a hospital yet.'
            }, status=status.HTTP_404_NOT_FOUND)
        serializer = HospitalSerializer(hospital, context={'request': request})
        return Response({'success': True, 'data': serializer.data})

    def update(self, request, *args, **kwargs):
        hospital = self.get_object()
        if not hospital:
            return Response({
                'success': False,
                'message': 'You have not registered a hospital yet.'
            }, status=status.HTTP_404_NOT_FOUND)
        partial = kwargs.pop('partial', True)
        serializer = HospitalUpdateSerializer(hospital, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({
            'success': True,
            'message': 'Hospital updated successfully.',
            'data': HospitalSerializer(hospital, context={'request': request}).data
        })


# ── 5. Super Admin — Approve / Reject ──────────────────────────────────────
class HospitalApproveRejectView(APIView):
    """
    POST /api/v1/hospitals/<id>/approve-reject/
    Super Admin approves or rejects a pending hospital.
    """
    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def post(self, request, pk):
        try:
            hospital = Hospital.objects.get(pk=pk)
        except Hospital.DoesNotExist:
            return Response({'success': False, 'message': 'Hospital not found.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = HospitalApproveRejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        action = serializer.validated_data['action']

        if action == 'approve':
            hospital.status = HospitalStatus.APPROVED
            hospital.rejection_reason = ''
            message = f'{hospital.hospital_name} has been approved.'
        else:
            hospital.status = HospitalStatus.REJECTED
            hospital.rejection_reason = serializer.validated_data.get('rejection_reason', '')
            message = f'{hospital.hospital_name} has been rejected.'

        hospital.save()

        return Response({
            'success': True,
            'message': message,
            'data': HospitalSerializer(hospital, context={'request': request}).data
        })


# ── 6. Pending Hospitals (Super Admin) ─────────────────────────────────────
class HospitalPendingListView(generics.ListAPIView):
    """
    GET /api/v1/hospitals/pending/
    Super Admin sees all PENDING hospitals.
    """
    serializer_class = HospitalListSerializer
    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def get_queryset(self):
        return Hospital.objects.filter(status=HospitalStatus.PENDING)

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True, context={'request': request})
        return Response({
            'success': True,
            'count': queryset.count(),
            'data': serializer.data
        })


# ── 7. Upload Documents ─────────────────────────────────────────────────────
class HospitalDocumentUploadView(generics.CreateAPIView):
    """
    POST /api/v1/hospitals/my-hospital/documents/
    Hospital Admin uploads verification documents.
    """
    serializer_class = HospitalDocumentUploadSerializer
    permission_classes = [IsAuthenticated, IsHospitalAdmin]
    parser_classes = [MultiPartParser, FormParser]

    def create(self, request, *args, **kwargs):
        if not hasattr(request.user, 'hospital'):
            return Response({'success': False, 'message': 'Register a hospital first.'}, status=status.HTTP_400_BAD_REQUEST)

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        doc = serializer.save(hospital=request.user.hospital)

        return Response({
            'success': True,
            'message': 'Document uploaded successfully.',
            'data': HospitalDocumentUploadSerializer(doc).data
        }, status=status.HTTP_201_CREATED)


# ── 8. Hospital Stats (Super Admin Dashboard) ───────────────────────────────
class HospitalStatsView(APIView):
    """
    GET /api/v1/hospitals/stats/
    Super Admin: overview of hospital counts by status.
    """
    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def get(self, request):
        total    = Hospital.objects.count()
        pending  = Hospital.objects.filter(status=HospitalStatus.PENDING).count()
        approved = Hospital.objects.filter(status=HospitalStatus.APPROVED).count()
        rejected = Hospital.objects.filter(status=HospitalStatus.REJECTED).count()

        return Response({
            'success': True,
            'data': {
                'total':    total,
                'pending':  pending,
                'approved': approved,
                'rejected': rejected,
            }
        })

# ── Blacklist / Unblacklist Hospital ─────────────────────────────────────────
class HospitalBlacklistView(APIView):
    """
    POST /api/v1/hospitals/<pk>/blacklist/
    POST /api/v1/hospitals/<pk>/unblacklist/
    Super Admin only.
    Blacklist  → hospital admin + all doctors चा is_active=False, email जाईल.
    Unblacklist → is_active=True restore होईल, email जाईल.
    """
    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def post(self, request, pk, action):
        from django.utils import timezone
        from django.core.mail import send_mail
        from django.conf import settings
        from apps.doctors.models import Doctor

        try:
            hospital = Hospital.objects.get(pk=pk)
        except Hospital.DoesNotExist:
            return Response({'success': False, 'message': 'Hospital not found.'},
                            status=status.HTTP_404_NOT_FOUND)

        if action == 'blacklist':
            if hospital.is_blacklisted:
                return Response({'success': False, 'message': 'Hospital is already blacklisted.'},
                                status=status.HTTP_400_BAD_REQUEST)

            reason = request.data.get('reason', '').strip()
            if not reason:
                return Response({'success': False, 'message': 'Blacklist reason is required.'},
                                status=status.HTTP_400_BAD_REQUEST)

            # Hospital blacklist करा
            hospital.is_blacklisted   = True
            hospital.blacklist_reason = reason
            hospital.blacklisted_at   = timezone.now()
            hospital.save()

            # Hospital admin ला block करा
            if hospital.admin:
                hospital.admin.is_active = False
                hospital.admin.save()

            # या hospital च्या सगळ्या doctors ला block करा
            doctors_blocked = 0
            for doctor in Doctor.objects.filter(hospital=hospital):
                if doctor.user and doctor.user.is_active:
                    doctor.user.is_active = False
                    doctor.user.save()
                    doctors_blocked += 1

            # ⚠️ Danger email hospital admin ला पाठवा
            admin_email = hospital.email or (hospital.admin.email if hospital.admin else None)
            if admin_email:
                try:
                    send_mail(
                        subject='⚠️ URGENT: Your Hospital Has Been Blacklisted',
                        message='',
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        recipient_list=[admin_email],
                        html_message=f"""
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <style>
    body {{ font-family: Arial, sans-serif; background: #f4f4f4; margin: 0; padding: 0; }}
    .container {{ max-width: 600px; margin: 40px auto; background: white;
                  border-radius: 8px; overflow: hidden; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
    .header {{ background: #dc2626; padding: 30px; text-align: center; }}
    .header h1 {{ color: white; margin: 0; font-size: 22px; }}
    .header p {{ color: #fecaca; margin: 8px 0 0; font-size: 14px; }}
    .body {{ padding: 30px; }}
    .alert-box {{ background: #fef2f2; border: 2px solid #dc2626; border-radius: 8px;
                  padding: 20px; margin: 20px 0; }}
    .alert-box h2 {{ color: #dc2626; margin: 0 0 10px; font-size: 16px; }}
    .reason-box {{ background: #fff7ed; border-left: 4px solid #f97316; padding: 16px;
                   border-radius: 4px; margin: 16px 0; }}
    .reason-box p {{ margin: 0; color: #7c2d12; font-size: 14px; }}
    .info-list {{ list-style: none; padding: 0; margin: 16px 0; }}
    .info-list li {{ padding: 8px 0; border-bottom: 1px solid #f3f4f6; font-size: 14px; color: #374151; }}
    .info-list li:before {{ content: "❌ "; }}
    .contact {{ background: #f9fafb; border-radius: 8px; padding: 16px; margin-top: 24px;
                font-size: 13px; color: #6b7280; text-align: center; }}
    .footer {{ background: #1f2937; color: #9ca3af; padding: 20px;
               text-align: center; font-size: 12px; }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>⚠️ Hospital Blacklisted</h1>
      <p>This is an urgent notice regarding your hospital account</p>
    </div>
    <div class="body">
      <p style="font-size:15px;color:#111827;">Dear <strong>{hospital.hospital_name}</strong> Team,</p>
      <p style="font-size:14px;color:#374151;">
        We regret to inform you that your hospital registration has been <strong style="color:#dc2626;">blacklisted</strong>
        on our healthcare platform by the Super Administrator.
      </p>

      <div class="alert-box">
        <h2>⛔ Account Suspended</h2>
        <p style="font-size:14px;color:#7f1d1d;margin:0;">
          All access to the platform has been immediately suspended for your hospital and associated doctors.
        </p>
      </div>

      <div class="reason-box">
        <p><strong>Reason for Blacklisting:</strong></p>
        <p style="margin-top:8px;">{reason}</p>
      </div>

      <p style="font-size:14px;color:#374151;font-weight:600;">What this means:</p>
      <ul class="info-list">
        <li>Hospital Admin account has been deactivated</li>
        <li>All {doctors_blocked} doctor account(s) have been deactivated</li>
        <li>No new appointments can be booked</li>
        <li>Existing appointments may be affected</li>
      </ul>

      <div class="contact">
        <p>If you believe this is an error, please contact our support team immediately.</p>
        <p>📧 support@healthcareplatform.com | 📞 1800-XXX-XXXX</p>
      </div>
    </div>
    <div class="footer">
      <p>© 2025 Healthcare Platform. This is an automated notification.</p>
      <p>Hospital: {hospital.hospital_name} | Registration: {hospital.registration_number}</p>
    </div>
  </div>
</body>
</html>
""",
                        fail_silently=True,
                    )
                except Exception:
                    pass  # Email fail झाला तरी action होणार

            return Response({
                'success': True,
                'message': f'Hospital "{hospital.hospital_name}" blacklisted successfully. '
                           f'{doctors_blocked} doctor(s) deactivated. Email sent.',
                'data': {
                    'hospital_id': hospital.id,
                    'hospital_name': hospital.hospital_name,
                    'is_blacklisted': True,
                    'blacklist_reason': reason,
                    'doctors_deactivated': doctors_blocked,
                }
            })

        elif action == 'unblacklist':
            if not hospital.is_blacklisted:
                return Response({'success': False, 'message': 'Hospital is not blacklisted.'},
                                status=status.HTTP_400_BAD_REQUEST)

            # Unblacklist करा
            hospital.is_blacklisted   = False
            hospital.blacklist_reason = ''
            hospital.blacklisted_at   = None
            hospital.save()

            # Hospital admin restore करा
            if hospital.admin:
                hospital.admin.is_active = True
                hospital.admin.save()

            # Doctors restore करा
            doctors_restored = 0
            for doctor in Doctor.objects.filter(hospital=hospital):
                if doctor.user and not doctor.user.is_active:
                    doctor.user.is_active = True
                    doctor.user.save()
                    doctors_restored += 1

            # Welcome back email
            admin_email = hospital.email or (hospital.admin.email if hospital.admin else None)
            if admin_email:
                try:
                    send_mail(
                        subject='✅ Your Hospital Has Been Reinstated',
                        message='',
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        recipient_list=[admin_email],
                        html_message=f"""
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <style>
    body {{ font-family: Arial, sans-serif; background: #f4f4f4; margin: 0; padding: 0; }}
    .container {{ max-width: 600px; margin: 40px auto; background: white;
                  border-radius: 8px; overflow: hidden; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
    .header {{ background: #16a34a; padding: 30px; text-align: center; }}
    .header h1 {{ color: white; margin: 0; font-size: 22px; }}
    .body {{ padding: 30px; }}
    .success-box {{ background: #f0fdf4; border: 2px solid #16a34a; border-radius: 8px;
                    padding: 20px; margin: 20px 0; text-align: center; }}
    .footer {{ background: #1f2937; color: #9ca3af; padding: 20px;
               text-align: center; font-size: 12px; }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>✅ Hospital Reinstated</h1>
    </div>
    <div class="body">
      <p style="font-size:15px;color:#111827;">Dear <strong>{hospital.hospital_name}</strong> Team,</p>
      <div class="success-box">
        <p style="font-size:16px;color:#15803d;font-weight:bold;margin:0;">
          🎉 Your hospital has been reinstated on our platform!
        </p>
      </div>
      <p style="font-size:14px;color:#374151;">
        Your hospital account and {doctors_restored} associated doctor account(s) have been reactivated.
        You can now log in and resume all platform activities.
      </p>
      <p style="font-size:14px;color:#6b7280;">
        If you have any questions, contact our support team.
      </p>
    </div>
    <div class="footer">
      <p>© 2025 Healthcare Platform</p>
    </div>
  </div>
</body>
</html>
""",
                        fail_silently=True,
                    )
                except Exception:
                    pass

            return Response({
                'success': True,
                'message': f'Hospital "{hospital.hospital_name}" unblacklisted. '
                           f'{doctors_restored} doctor(s) reactivated.',
                'data': {
                    'hospital_id': hospital.id,
                    'hospital_name': hospital.hospital_name,
                    'is_blacklisted': False,
                    'doctors_restored': doctors_restored,
                }
            })

        return Response({'success': False, 'message': 'Invalid action.'},
                        status=status.HTTP_400_BAD_REQUEST)
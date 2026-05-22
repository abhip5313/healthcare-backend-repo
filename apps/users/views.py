"""
Views for User Authentication with Email OTP Verification

Registration Flow:
  Step 1: POST /api/v1/auth/send-otp/
          → Email check करतो (already exists तर alert)
          → OTP send करतो email वर
          → Returns: {email} for tracking

  Step 2: POST /api/v1/auth/verify-email-otp/
          → Email OTP verify करतो

  Step 3: POST /api/v1/auth/complete-registration/
          → Email OTP verified असल्यास account create करतो

  NOTE: Mobile/Phone OTP पूर्णपणे काढला आहे.
"""
from django.utils import timezone
from rest_framework import status, generics
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.exceptions import TokenError

from .models import User, OTPVerification
from .serializers import (
    RegisterSerializer,
    UserSerializer,
    UpdateProfileSerializer,
    ChangePasswordSerializer,
    CustomTokenObtainPairSerializer,
    SendOTPSerializer,
    VerifyEmailOTPSerializer,
    ResendOTPSerializer,
    CompleteRegistrationSerializer,
)
from .permissions import IsSuperAdmin
from .otp_utils import generate_otp, send_email_otp


MAX_OTP_ATTEMPTS = 5


class DynamicPageSizePagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 1000


# ─── OTP Registration Views ───────────────────────────────────────────────────

class SendOTPView(APIView):
    """
    POST /api/v1/auth/send-otp/

    Registration Step 1:
    - Email DB मध्ये exists का check करतो → Alert देतो
    - OTP generate करतो आणि email वर पाठवतो
    - Registration data temporarily save करतो
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = SendOTPSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                'success': False,
                'message': 'Validation failed.',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data
        email = data['email']

        # पुराने pending OTPs delete करतो (same email साठी)
        OTPVerification.objects.filter(
            email=email,
            otp_type='REGISTRATION',
            is_used=False
        ).delete()

        # Email OTP generate करतो
        email_otp = generate_otp()

        # Registration data temporarily store करतो
        registration_data = {
            'full_name': data['full_name'],
            'email': email,
            'phone_number': data.get('phone_number', '') or '',
            'role': data['role'],
            'password': data['password'],
        }

        otp_record = OTPVerification.objects.create(
            email=email,
            phone_number=None,   # phone OTP नाही
            email_otp=email_otp,
            phone_otp=None,      # phone OTP नाही
            otp_type='REGISTRATION',
            registration_data=registration_data,
        )

        # Email OTP पाठवतो
        email_sent = send_email_otp(email, email_otp, purpose="registration")

        if not email_sent:
            otp_record.delete()
            return Response({
                'success': False,
                'message': 'Email पाठवताना error आला. कृपया पुन्हा प्रयत्न करा.'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response({
            'success': True,
            'message': f'OTP पाठवला आहे {email} वर.',
            'email': email,
            'expires_in_minutes': 10,
        }, status=status.HTTP_200_OK)


class VerifyEmailOTPView(APIView):
    """
    POST /api/v1/auth/verify-email-otp/

    Email OTP verify करतो.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = VerifyEmailOTPSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)

        email = serializer.validated_data['email']
        otp = serializer.validated_data['otp']

        try:
            otp_record = OTPVerification.objects.filter(
                email=email,
                otp_type='REGISTRATION',
                is_used=False,
                email_verified=False
            ).latest('created_at')
        except OTPVerification.DoesNotExist:
            return Response({
                'success': False,
                'message': 'OTP record सापडला नाही. कृपया पुन्हा registration सुरू करा.'
            }, status=status.HTTP_404_NOT_FOUND)

        if otp_record.is_expired():
            return Response({
                'success': False,
                'message': 'OTP expire झाला आहे. कृपया नवीन OTP मागवा.',
                'can_resend': True
            }, status=status.HTTP_400_BAD_REQUEST)

        if otp_record.attempts >= MAX_OTP_ATTEMPTS:
            return Response({
                'success': False,
                'message': 'खूप जास्त चुकीचे OTP टाकले. कृपया नवीन OTP मागवा.',
                'can_resend': True
            }, status=status.HTTP_400_BAD_REQUEST)

        if otp_record.email_otp != otp:
            otp_record.attempts += 1
            otp_record.save()
            remaining = MAX_OTP_ATTEMPTS - otp_record.attempts
            return Response({
                'success': False,
                'message': f'चुकीचा OTP. {remaining} प्रयत्न शिल्लक आहेत.'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Email verified!
        otp_record.email_verified = True
        otp_record.attempts = 0
        otp_record.save()

        return Response({
            'success': True,
            'message': 'Email verify झाला! आता account create करा.',
            'next_step': 'complete_registration',
            'email': email,
        }, status=status.HTTP_200_OK)


class ResendOTPView(APIView):
    """
    POST /api/v1/auth/resend-otp/

    Email OTP resend करतो.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ResendOTPSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)

        email = serializer.validated_data['email']

        try:
            otp_record = OTPVerification.objects.filter(
                email=email,
                otp_type='REGISTRATION',
                is_used=False
            ).latest('created_at')
        except OTPVerification.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Active OTP session सापडला नाही. कृपया registration पुन्हा सुरू करा.'
            }, status=status.HTTP_404_NOT_FOUND)

        if otp_record.email_verified:
            return Response({
                'success': False,
                'message': 'Email आधीच verify झाला आहे.'
            }, status=status.HTTP_400_BAD_REQUEST)

        from datetime import timedelta
        new_otp = generate_otp()
        otp_record.email_otp = new_otp
        otp_record.expires_at = timezone.now() + timedelta(minutes=10)
        otp_record.attempts = 0
        otp_record.save()

        send_email_otp(email, new_otp, purpose="registration")

        return Response({
            'success': True,
            'message': f'नवीन OTP {email} वर पाठवला.',
            'expires_in_minutes': 10,
        }, status=status.HTTP_200_OK)


class CompleteRegistrationView(APIView):
    """
    POST /api/v1/auth/complete-registration/

    Step 3: Email OTP verify झाल्यावर account create करतो.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = CompleteRegistrationSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)

        email = serializer.validated_data['email']

        try:
            otp_record = OTPVerification.objects.filter(
                email=email,
                otp_type='REGISTRATION',
                is_used=False,
            ).latest('created_at')
        except OTPVerification.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Verification session सापडला नाही. कृपया पुन्हा registration करा.'
            }, status=status.HTTP_404_NOT_FOUND)

        if otp_record.is_expired():
            return Response({
                'success': False,
                'message': 'Session expire झाला. कृपया पुन्हा registration करा.'
            }, status=status.HTTP_400_BAD_REQUEST)

        if not otp_record.email_verified:
            return Response({
                'success': False,
                'message': 'Email OTP verify करा आधी.',
                'next_step': 'verify_email_otp'
            }, status=status.HTTP_400_BAD_REQUEST)

        reg_data = otp_record.registration_data
        if not reg_data:
            return Response({
                'success': False,
                'message': 'Registration data सापडला नाही.'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Race condition check
        if User.objects.filter(email=email).exists():
            otp_record.is_used = True
            otp_record.save()
            return Response({
                'success': False,
                'message': 'हा email आधीच registered आहे. Login करा.'
            }, status=status.HTTP_409_CONFLICT)

        # Account create करतो
        user = User(
            full_name=reg_data['full_name'],
            email=reg_data['email'],
            phone_number=reg_data.get('phone_number') or None,
            role=reg_data['role'],
            is_verified=True,
        )
        user.set_password(reg_data['password'])
        user.save()

        otp_record.is_used = True
        otp_record.save()

        refresh = RefreshToken.for_user(user)

        return Response({
            'success': True,
            'message': f'स्वागत आहे {user.full_name}! Account यशस्वीपणे तयार झाला.',
            'user': UserSerializer(user).data,
            'tokens': {
                'refresh': str(refresh),
                'access': str(refresh.access_token),
            }
        }, status=status.HTTP_201_CREATED)


# ─── Existing Views (unchanged) ───────────────────────────────────────────────

class RegisterView(generics.CreateAPIView):
    """Legacy register (without OTP) - Super Admin use करू शकतो."""
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        return Response({
            'success': True,
            'message': 'Registration successful.',
            'user': UserSerializer(user).data,
            'tokens': {
                'refresh': str(refresh),
                'access': str(refresh.access_token),
            }
        }, status=status.HTTP_201_CREATED)


class LoginView(TokenObtainPairView):
    """POST /api/v1/auth/login/"""
    permission_classes = [AllowAny]
    serializer_class = CustomTokenObtainPairSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except Exception:
            return Response({
                'success': False,
                'message': 'Invalid email or password.',
            }, status=status.HTTP_401_UNAUTHORIZED)

        user = serializer.user

        if not user.is_active:
            blacklist_msg = 'Your account has been deactivated.'
            if user.role == 'HOSPITAL_ADMIN':
                try:
                    hospital = user.hospital
                    if hospital.is_blacklisted:
                        blacklist_msg = (
                            f'Your hospital "{hospital.hospital_name}" has been blacklisted. '
                            f'Reason: {hospital.blacklist_reason or "Contact Super Admin."}'
                        )
                except Exception:
                    pass
            elif user.role == 'DOCTOR':
                try:
                    hospital = user.doctor_profile.hospital
                    if hospital and hospital.is_blacklisted:
                        blacklist_msg = (
                            f'Your hospital "{hospital.hospital_name}" has been blacklisted.'
                        )
                except Exception:
                    pass
            return Response({
                'success': False,
                'message': blacklist_msg,
            }, status=status.HTTP_403_FORBIDDEN)

        if user.role == 'DOCTOR':
            try:
                doctor = user.doctor_profile
                if doctor.is_blacklisted:
                    return Response({
                        'success': False,
                        'message': (
                            f'Your account has been blacklisted. '
                            f'Reason: {doctor.blacklist_reason or "Contact hospital admin."}'
                        ),
                    }, status=status.HTTP_403_FORBIDDEN)
            except Exception:
                pass

        return Response({
            'success': True,
            'message': 'Login successful.',
            **serializer.validated_data
        }, status=status.HTTP_200_OK)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get('refresh')
        if not refresh_token:
            return Response({'success': False, 'message': 'Refresh token is required.'}, status=400)
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response({'success': True, 'message': 'Logged out successfully.'})
        except TokenError:
            return Response({'success': False, 'message': 'Invalid or expired token.'}, status=400)


class ProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return UpdateProfileSerializer
        return UserSerializer

    def get_object(self):
        return self.request.user

    def retrieve(self, request, *args, **kwargs):
        return Response({'success': True, 'data': UserSerializer(self.get_object()).data})

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        user = self.get_object()
        serializer = UpdateProfileSerializer(user, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({'success': True, 'message': 'Profile updated.', 'data': UserSerializer(user).data})


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data['new_password'])
        user.save()
        return Response({'success': True, 'message': 'Password changed successfully.'})


class UserListView(generics.ListAPIView):
    queryset = User.objects.all().order_by('-created_at')
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated, IsSuperAdmin]
    pagination_class = DynamicPageSizePagination

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response({'success': True, 'count': queryset.count(), 'data': serializer.data})


class UserToggleActiveView(APIView):
    permission_classes = [IsAuthenticated, IsSuperAdmin]

    def post(self, request, pk):
        try:
            user = User.objects.get(pk=pk)
        except User.DoesNotExist:
            return Response({'success': False, 'message': 'User not found.'}, status=404)
        if user.pk == request.user.pk:
            return Response({'success': False, 'message': 'Cannot deactivate yourself.'}, status=400)
        if user.role == 'SUPER_ADMIN':
            return Response({'success': False, 'message': 'Cannot deactivate Super Admin.'}, status=400)
        user.is_active = not user.is_active
        user.save()
        action = 'activated' if user.is_active else 'deactivated'
        return Response({'success': True, 'message': f'User "{user.full_name}" {action}.', 'data': UserSerializer(user).data})


class HealthCheckView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({'success': True, 'message': 'Healthcare Platform API is running.', 'version': '1.0.0'})
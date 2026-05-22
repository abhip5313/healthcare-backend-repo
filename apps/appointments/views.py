from rest_framework import generics, status, filters
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from django.utils import timezone

from apps.users.permissions import IsPatient, IsDoctor, IsHospitalAdmin
from apps.users.models import UserRole
from .models import Appointment, AppointmentStatus
from .serializers import (
    AppointmentCreateSerializer,
    AppointmentListSerializer,
    AppointmentDetailSerializer,
    AppointmentStatusUpdateSerializer,
    RescheduleSerializer,
)
from apps.video.meeting_service import (
    create_meeting_room,
    delete_meeting_room,
    create_meeting_token,
)


# ── Helper: send confirmation email + notification ───────────────────────────
def _post_confirm_tasks(appointment):
    """
    Called after Doctor confirms.
    - Creates Daily.co room
    - Saves meeting_link on appointment
    - Sends email to both patient & doctor
    - Creates Notification records for both
    """
    # 1. Create Daily.co meeting room
    dt_str = f'{appointment.appointment_date} {appointment.appointment_time}'
    result = create_meeting_room(appointment.id, dt_str)

    if result['success']:
        appointment.meeting_link      = result['meeting_link']
        appointment.meeting_room_name = result['room_name']
        appointment.save(update_fields=['meeting_link', 'meeting_room_name'])

    # 2. Send email notifications (import here to avoid circular imports)
    try:
        from apps.notifications.tasks import send_confirmation_email
        send_confirmation_email(appointment.id, result.get('meeting_link', ''))
    except Exception:
        pass  # email failure should NOT block the API response

    # 3. Create Notification records
    try:
        from apps.notifications.models import Notification, NotificationType
        msg_patient = (
            f'Your appointment with Dr. {appointment.doctor.user.full_name} on '
            f'{appointment.appointment_date} at {appointment.appointment_time} '
            f'has been confirmed. Meeting link sent to your email.'
        )
        msg_doctor = (
            f'You confirmed appointment with {appointment.patient.full_name} on '
            f'{appointment.appointment_date} at {appointment.appointment_time}.'
        )
        Notification.objects.bulk_create([
            Notification(
                user=appointment.patient,
                appointment=appointment,
                message=msg_patient,
                notif_type=NotificationType.APPOINTMENT_CONFIRMED,
            ),
            Notification(
                user=appointment.doctor.user,
                appointment=appointment,
                message=msg_doctor,
                notif_type=NotificationType.APPOINTMENT_CONFIRMED,
            ),
        ])
    except Exception:
        pass


def _post_cancel_tasks(appointment):
    """Delete the Daily.co room + notify both parties."""
    # Delete room
    if appointment.meeting_room_name:
        delete_meeting_room(appointment.meeting_room_name)
        appointment.meeting_link      = None
        appointment.meeting_room_name = None
        appointment.save(update_fields=['meeting_link', 'meeting_room_name'])

    # Notification records
    try:
        from apps.notifications.models import Notification, NotificationType
        msg = (
            f'Appointment on {appointment.appointment_date} at '
            f'{appointment.appointment_time} has been cancelled.'
        )
        Notification.objects.bulk_create([
            Notification(
                user=appointment.patient,
                appointment=appointment,
                message=msg,
                notif_type=NotificationType.APPOINTMENT_CANCELLED,
            ),
            Notification(
                user=appointment.doctor.user,
                appointment=appointment,
                message=msg,
                notif_type=NotificationType.APPOINTMENT_CANCELLED,
            ),
        ])
    except Exception:
        pass


# ── 1. Book Appointment (Patient) ────────────────────────────────────────────
class BookAppointmentView(generics.CreateAPIView):
    """
    POST /api/v1/appointments/book/
    Patient books an appointment with a doctor.
    """
    serializer_class   = AppointmentCreateSerializer
    permission_classes = [IsAuthenticated, IsPatient]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appointment = serializer.save()
        return Response({
            'success': True,
            'message': 'Appointment booked! Waiting for doctor confirmation.',
            'data': AppointmentDetailSerializer(appointment).data
        }, status=status.HTTP_201_CREATED)


# ── 2. My Appointments (Patient) ─────────────────────────────────────────────
class PatientAppointmentListView(generics.ListAPIView):
    """
    GET /api/v1/appointments/my-appointments/
    """
    serializer_class   = AppointmentListSerializer
    permission_classes = [IsAuthenticated, IsPatient]
    filter_backends    = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields   = ['status']
    ordering_fields    = ['appointment_date', 'created_at']

    def get_queryset(self):
        return Appointment.objects.filter(
            patient=self.request.user
        ).select_related('doctor__user', 'doctor__hospital')

    def list(self, request, *args, **kwargs):
        queryset   = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'success': True,
            'count': queryset.count(),
            'data': serializer.data
        })


# ── 3. Doctor Appointments ────────────────────────────────────────────────────
class DoctorAppointmentListView(generics.ListAPIView):
    """
    GET /api/v1/appointments/doctor-appointments/
    """
    serializer_class   = AppointmentListSerializer
    permission_classes = [IsAuthenticated, IsDoctor]
    filter_backends    = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields   = ['status']
    ordering_fields    = ['appointment_date']

    def get_queryset(self):
        try:
            doctor = self.request.user.doctor_profile
            return Appointment.objects.filter(
                doctor=doctor
            ).select_related('patient', 'doctor__user', 'doctor__hospital')
        except Exception:
            return Appointment.objects.none()

    def list(self, request, *args, **kwargs):
        queryset   = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'success': True,
            'count': queryset.count(),
            'data': serializer.data
        })


# ── 4. Appointment Detail ─────────────────────────────────────────────────────
class AppointmentDetailView(generics.RetrieveAPIView):
    """
    GET /api/v1/appointments/<id>/
    """
    serializer_class   = AppointmentDetailSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user

        if user.role == UserRole.PATIENT:
            return Appointment.objects.filter(patient=user)

        elif user.role == UserRole.DOCTOR:
            try:
                return Appointment.objects.filter(
                    doctor=user.doctor_profile
                )
            except Exception:
                return Appointment.objects.none()

        elif user.role == UserRole.HOSPITAL_ADMIN:
            # Hospital admin ला त्यांच्या hospital चे appointments दिसतील
            try:
                hosp = user.hospital
                return Appointment.objects.filter(
                    doctor__hospital=hosp
                )
            except Exception:
                return Appointment.objects.none()

        elif user.role == UserRole.SUPER_ADMIN:
            return Appointment.objects.all()

        return Appointment.objects.none()

    def retrieve(self, request, *args, **kwargs):
        instance   = self.get_object()
        serializer = self.get_serializer(instance)

        return Response({
            'success': True,
            'data': serializer.data
        })


# ── 5. Update Appointment Status ──────────────────────────────────────────────
class AppointmentStatusUpdateView(APIView):
    """
    POST /api/v1/appointments/<id>/update-status/

    Doctor  → CONFIRMED (auto-creates meeting room), REJECTED, COMPLETED
    Patient → CANCELLED (auto-deletes meeting room)

    Hospital Admin / Super Admin → only CANCELLED

    COMPLETED is only allowed when meeting_joined_at is set
    (i.e. at least one party joined the video call).
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        user = request.user

        try:
            if user.role == UserRole.PATIENT:
                appointment = Appointment.objects.get(
                    pk=pk,
                    patient=user
                )

            elif user.role == UserRole.DOCTOR:
                appointment = Appointment.objects.get(
                    pk=pk,
                    doctor=user.doctor_profile
                )

            elif user.role == UserRole.HOSPITAL_ADMIN:
                # Hospital admin त्यांच्या hospital चे appointments cancel करू शकतो
                appointment = Appointment.objects.get(
                    pk=pk,
                    doctor__hospital=user.hospital
                )

            elif user.role == UserRole.SUPER_ADMIN:
                appointment = Appointment.objects.get(pk=pk)

            else:
                return Response(
                    {
                        'success': False,
                        'message': 'Permission denied.'
                    },
                    status=status.HTTP_403_FORBIDDEN
                )

        except Appointment.DoesNotExist:
            return Response(
                {
                    'success': False,
                    'message': 'Appointment not found.'
                },
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = AppointmentStatusUpdateSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        new_status = serializer.validated_data['status']

        # ── Permission checks ────────────────────────────────────────

        # Patient → only CANCELLED
        if user.role == UserRole.PATIENT:

            if new_status != 'CANCELLED':
                return Response(
                    {
                        'success': False,
                        'message': 'Patients can only cancel appointments.'
                    },
                    status=status.HTTP_403_FORBIDDEN
                )

        # Hospital Admin / Super Admin → only CANCELLED
        elif user.role in (
            UserRole.HOSPITAL_ADMIN,
            UserRole.SUPER_ADMIN
        ):

            if new_status != 'CANCELLED':
                return Response(
                    {
                        'success': False,
                        'message': 'Hospital Admin can only cancel appointments.'
                    },
                    status=status.HTTP_403_FORBIDDEN
                )

        # Doctor permissions
        elif user.role == UserRole.DOCTOR:

            if new_status == 'CANCELLED':
                return Response(
                    {
                        'success': False,
                        'message': 'Doctors cannot cancel. Use REJECTED instead.'
                    },
                    status=status.HTTP_403_FORBIDDEN
                )

            # Complete only allowed after meeting was joined
            if (
                new_status == 'COMPLETED'
                and not appointment.meeting_joined_at
            ):
                return Response(
                    {
                        'success': False,
                        'message': (
                            'Cannot complete appointment before '
                            'the video consultation is joined.'
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

        # ── Apply status change ──────────────────────────────────────

        old_status = appointment.status
        appointment.status = new_status

        if new_status == 'CANCELLED':
            appointment.cancellation_reason = (
                serializer.validated_data.get(
                    'cancellation_reason',
                    ''
                )
            )

        if new_status == 'COMPLETED':
            appointment.notes = serializer.validated_data.get(
                'notes',
                ''
            )

        appointment.save()

        # ── Post-status side-effects ─────────────────────────────────

        if (
            new_status == 'CONFIRMED'
            and old_status == 'PENDING'
        ):
            _post_confirm_tasks(appointment)

        elif new_status in ('CANCELLED', 'REJECTED'):
            _post_cancel_tasks(appointment)

        # Reload to include new meeting_link etc.
        appointment.refresh_from_db()

        return Response({
            'success': True,
            'message': f'Appointment {new_status.lower()} successfully.',
            'data': AppointmentDetailSerializer(appointment).data
        })
# ── 6. Reschedule Appointment (Patient) ──────────────────────────────────────
class RescheduleAppointmentView(APIView):
    """
    POST /api/v1/appointments/<id>/reschedule/
    Patient reschedules a PENDING or CONFIRMED appointment.
    Old Daily.co room is deleted; new one will be created when doctor re-confirms.
    """
    permission_classes = [IsAuthenticated, IsPatient]

    def post(self, request, pk):
        try:
            appointment = Appointment.objects.get(pk=pk, patient=request.user)
        except Appointment.DoesNotExist:
            return Response(
                {'success': False, 'message': 'Appointment not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

        if appointment.status not in ['PENDING', 'CONFIRMED']:
            return Response(
                {'success': False,
                 'message': 'Only PENDING or CONFIRMED appointments can be rescheduled.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = RescheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Delete old Daily.co room before rescheduling
        if appointment.meeting_room_name:
            delete_meeting_room(appointment.meeting_room_name)

        appointment.appointment_date  = serializer.validated_data['appointment_date']
        appointment.appointment_time  = serializer.validated_data['appointment_time']
        appointment.status            = AppointmentStatus.PENDING  # reset to pending
        appointment.meeting_link      = None
        appointment.meeting_room_name = None
        appointment.meeting_joined_at = None
        appointment.save()

        # Notify doctor
        try:
            from apps.notifications.models import Notification, NotificationType
            Notification.objects.create(
                user=appointment.doctor.user,
                appointment=appointment,
                message=(
                    f'{appointment.patient.full_name} rescheduled their appointment to '
                    f'{appointment.appointment_date} at {appointment.appointment_time}. '
                    f'Please confirm again.'
                ),
                notif_type=NotificationType.APPOINTMENT_RESCHEDULED,
            )
        except Exception:
            pass

        return Response({
            'success': True,
            'message': 'Appointment rescheduled. Waiting for doctor confirmation.',
            'data': AppointmentDetailSerializer(appointment).data
        })


# ── 7. Join Meeting — mark joined_at ─────────────────────────────────────────
class JoinMeetingView(APIView):
    """
    POST /api/v1/appointments/<id>/join-meeting/

    Called when patient OR doctor clicks "Join Meeting".
    - Sets meeting_joined_at (first join only)
    - Returns a Daily.co meeting token for the private room
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        user = request.user
        try:
            if user.role == UserRole.PATIENT:
                appointment = Appointment.objects.get(pk=pk, patient=user)
            elif user.role == UserRole.DOCTOR:
                appointment = Appointment.objects.get(
                    pk=pk, doctor=user.doctor_profile
                )
            else:
                return Response(
                    {'success': False, 'message': 'Permission denied.'},
                    status=status.HTTP_403_FORBIDDEN
                )
        except Appointment.DoesNotExist:
            return Response(
                {'success': False, 'message': 'Appointment not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

        if appointment.status != 'CONFIRMED':
            return Response(
                {'success': False,
                 'message': 'Meeting is only available for confirmed appointments.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not appointment.meeting_link:
            return Response(
                {'success': False, 'message': 'Meeting link not available yet.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Mark first join time (enables Complete button for doctor)
        if not appointment.meeting_joined_at:
            appointment.meeting_joined_at = timezone.now()
            appointment.save(update_fields=['meeting_joined_at'])

        # Generate a Daily.co token for this user
        is_owner   = (user.role == UserRole.DOCTOR)
        token_data = create_meeting_token(
            room_name=appointment.meeting_room_name,
            user_name=user.full_name,
            is_owner=is_owner,
        )

        return Response({
            'success': True,
            'meeting_link': appointment.meeting_link,
            'token': token_data.get('token') if token_data['success'] else None,
            'meeting_joined_at': appointment.meeting_joined_at,
            'doctor_id': appointment.doctor.id,  # frontend redirect साठी
        })


# ── 8. Appointment Stats ──────────────────────────────────────────────────────
class AppointmentStatsView(APIView):
    """
    GET /api/v1/appointments/stats/
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role == UserRole.DOCTOR:
            try:
                doctor = user.doctor_profile
                qs     = Appointment.objects.filter(doctor=doctor)
            except Exception:
                qs = Appointment.objects.none()
        elif user.role == UserRole.PATIENT:
            qs = Appointment.objects.filter(patient=user)
        else:
            qs = Appointment.objects.none()

        return Response({
            'success': True,
            'data': {
                'total':     qs.count(),
                'pending':   qs.filter(status='PENDING').count(),
                'confirmed': qs.filter(status='CONFIRMED').count(),
                'completed': qs.filter(status='COMPLETED').count(),
                'cancelled': qs.filter(status='CANCELLED').count(),
            }
        })
    
class DoctorPatientListView(APIView):
    """
    GET /api/v1/appointments/my-patients/
    Doctor ला त्याच्या सगळ्या unique patients ची list मिळेल.
    प्रत्येक patient साठी: total appointments, last appointment, last status.
    """
    permission_classes = [IsAuthenticated, IsDoctor]

    def get(self, request):
        try:
            doctor = request.user.doctor_profile
        except Exception:
            return Response({'success': False, 'message': 'Doctor profile not found.'},
                            status=status.HTTP_404_NOT_FOUND)

        from django.db.models import Count, Max
        from apps.users.models import User

        # Doctor च्या सगळ्या appointments मधून unique patients काढा
        patient_stats = (
            Appointment.objects
            .filter(doctor=doctor)
            .values('patient__id', 'patient__full_name', 'patient__email', 'patient__phone_number')
            .annotate(
                total_appointments=Count('id'),
                last_appointment_date=Max('appointment_date'),
            )
            .order_by('-last_appointment_date')
        )

        results = []
        for p in patient_stats:
            # Last appointment चा status
            last_appt = (
                Appointment.objects
                .filter(doctor=doctor, patient__id=p['patient__id'])
                .order_by('-appointment_date', '-appointment_time')
                .first()
            )
            results.append({
                'patient_id':           p['patient__id'],
                'patient_name':         p['patient__full_name'],
                'patient_email':        p['patient__email'],
                'patient_phone':        p['patient__phone_number'],
                'total_appointments':   p['total_appointments'],
                'last_appointment_date': str(p['last_appointment_date']) if p['last_appointment_date'] else None,
                'last_appointment_status': last_appt.status if last_appt else None,
                'last_appointment_time':   str(last_appt.appointment_time) if last_appt else None,
            })

        return Response({'success': True, 'count': len(results), 'data': results})


# ── 10. Doctor → Single Patient Detail ───────────────────────────────────────
class DoctorPatientDetailView(APIView):
    """
    GET /api/v1/appointments/my-patients/<patient_id>/
    Doctor ला एका specific patient चा पूर्ण detail मिळेल:
    - Patient info
    - All appointments with this doctor
    - All prescriptions written by this doctor for this patient
    - Chat room id (जर असेल तर)
    """
    permission_classes = [IsAuthenticated, IsDoctor]

    def get(self, request, patient_id):
        from apps.users.models import User, UserRole
        from apps.prescriptions.models import Prescription
        from apps.prescriptions.serializers import PrescriptionListSerializer

        try:
            doctor = request.user.doctor_profile
        except Exception:
            return Response({'success': False, 'message': 'Doctor profile not found.'},
                            status=status.HTTP_404_NOT_FOUND)

        # Patient exists आणि हा doctor चा patient आहे का check करा
        try:
            patient = User.objects.get(id=patient_id, role=UserRole.PATIENT)
        except User.DoesNotExist:
            return Response({'success': False, 'message': 'Patient not found.'},
                            status=status.HTTP_404_NOT_FOUND)

        appointments = Appointment.objects.filter(
            doctor=doctor, patient=patient
        ).order_by('-appointment_date', '-appointment_time')

        if not appointments.exists():
            return Response({'success': False,
                             'message': 'This patient has no appointments with you.'},
                            status=status.HTTP_404_NOT_FOUND)

        # Prescriptions
        prescriptions = Prescription.objects.filter(
            doctor=doctor, patient=patient
        ).order_by('-created_at')

        # Chat room
        chat_room_id = None
        try:
            from apps.chat.models import ChatRoom
            room = ChatRoom.objects.filter(patient=patient, doctor=request.user).first()
            if room:
                chat_room_id = room.id
        except Exception:
            pass

        # Appointment stats
        total = appointments.count()
        completed  = appointments.filter(status='COMPLETED').count()
        cancelled  = appointments.filter(status='CANCELLED').count()
        pending    = appointments.filter(status='PENDING').count()
        confirmed  = appointments.filter(status='CONFIRMED').count()

        appt_data = AppointmentListSerializer(appointments, many=True).data
        presc_data = PrescriptionListSerializer(prescriptions, many=True).data

        return Response({
            'success': True,
            'data': {
                'patient': {
                    'id':           patient.id,
                    'full_name':    patient.full_name,
                    'email':        patient.email,
                    'phone_number': patient.phone_number,
                },
                'chat_room_id': chat_room_id,
                'appointment_stats': {
                    'total':     total,
                    'completed': completed,
                    'cancelled': cancelled,
                    'pending':   pending,
                    'confirmed': confirmed,
                },
                'appointments':  appt_data,
                'prescriptions': presc_data,
            }
        })
# ── 11. Hospital Admin → All Appointments of their hospital ──────────────────
class HospitalAdminAppointmentListView(generics.ListAPIView):
    """
    GET /api/v1/appointments/hospital-appointments/
    Hospital Admin ला त्यांच्या hospital च्या सगळ्या doctors च्या appointments दिसतील.
    Filter: ?status=PENDING, ?doctor_id=5, ?date=2025-01-01
    """
    serializer_class   = AppointmentListSerializer
    permission_classes = [IsAuthenticated, IsHospitalAdmin]
    filter_backends    = [DjangoFilterBackend, filters.OrderingFilter, filters.SearchFilter]
    filterset_fields   = ['status']
    ordering_fields    = ['appointment_date', 'created_at']
    search_fields      = ['patient__full_name', 'doctor__user__full_name']

    def get_queryset(self):
        try:
            hospital = self.request.user.hospital
        except Exception:
            return Appointment.objects.none()

        qs = Appointment.objects.filter(
            doctor__hospital=hospital
        ).select_related('patient', 'doctor__user', 'doctor__hospital')

        # Optional filter by doctor
        doctor_id = self.request.query_params.get('doctor_id')
        if doctor_id:
            qs = qs.filter(doctor__id=doctor_id)

        # Optional filter by date
        date = self.request.query_params.get('date')
        if date:
            qs = qs.filter(appointment_date=date)

        return qs.order_by('-appointment_date', '-appointment_time')

    def list(self, request, *args, **kwargs):
        queryset   = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)

        # Stats for admin dashboard
        total     = queryset.count()
        pending   = queryset.filter(status='PENDING').count()
        confirmed = queryset.filter(status='CONFIRMED').count()
        completed = queryset.filter(status='COMPLETED').count()
        cancelled = queryset.filter(status='CANCELLED').count()

        return Response({
            'success': True,
            'count': total,
            'stats': {
                'total':     total,
                'pending':   pending,
                'confirmed': confirmed,
                'completed': completed,
                'cancelled': cancelled,
            },
            'data': serializer.data
        })
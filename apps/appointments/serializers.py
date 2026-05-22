from rest_framework import serializers
from django.utils import timezone
import datetime
from .models import Appointment, AppointmentStatus
from apps.doctors.models import Doctor, DoctorSlot


class AppointmentCreateSerializer(serializers.ModelSerializer):
    """Patient books an appointment."""

    class Meta:
        model  = Appointment
        fields = [
            'doctor', 'slot', 'appointment_date',
            'appointment_time', 'reason',
        ]

    def validate_doctor(self, value):
        if value.status != 'APPROVED':
            raise serializers.ValidationError(
                'This doctor is not available for appointments.'
            )
        return value

    def validate_appointment_date(self, value):
        if value < timezone.now().date():
            raise serializers.ValidationError(
                'Appointment date cannot be in the past.'
            )
        return value

    def validate(self, attrs):
        doctor = attrs.get('doctor')
        date   = attrs.get('appointment_date')
        time   = attrs.get('appointment_time')

        # Check duplicate appointment
        if Appointment.objects.filter(
            doctor=doctor,
            appointment_date=date,
            appointment_time=time,
            status__in=['PENDING', 'CONFIRMED']
        ).exists():
            raise serializers.ValidationError(
                'This time slot is already booked. Please choose another.'
            )
        return attrs

    def create(self, validated_data):
        patient     = self.context['request'].user
        appointment = Appointment.objects.create(
            patient=patient, **validated_data
        )
        return appointment


class AppointmentListSerializer(serializers.ModelSerializer):
    patient_name  = serializers.CharField(source='patient.full_name')
    patient_id    = serializers.IntegerField(source='patient.id')  # ← हे add करा
    doctor_name   = serializers.SerializerMethodField()
    hospital_name = serializers.SerializerMethodField()
    specialization = serializers.SerializerMethodField()

    class Meta:
        model  = Appointment
        fields = [
            'id', 'patient_id', 'patient_name',
            'doctor_name', 'hospital_name',
            'specialization', 'appointment_date',
            'appointment_time', 'status', 'reason', 'created_at',
        ]

    def get_doctor_name(self, obj):
        return f'Dr. {obj.doctor.user.full_name}'

    def get_hospital_name(self, obj):
        return obj.doctor.hospital.hospital_name if obj.doctor.hospital else None

    def get_specialization(self, obj):
        return obj.doctor.specialization


class AppointmentDetailSerializer(serializers.ModelSerializer):
    """Full appointment details — includes video call fields."""
    patient_name     = serializers.CharField(source='patient.full_name')
    patient_email    = serializers.CharField(source='patient.email')
    patient_phone    = serializers.CharField(source='patient.phone_number')
    doctor_name      = serializers.SerializerMethodField()
    doctor_phone     = serializers.SerializerMethodField()
    hospital_name    = serializers.SerializerMethodField()
    specialization   = serializers.SerializerMethodField()
    consultation_fee = serializers.SerializerMethodField()
    has_meeting      = serializers.BooleanField(read_only=True)
    meeting_was_joined = serializers.BooleanField(read_only=True)

    class Meta:
        model  = Appointment
        fields = [
            'id', 'patient_name', 'patient_email', 'patient_phone',
            'doctor_name', 'doctor_phone', 'hospital_name',
            'specialization', 'consultation_fee',
            'appointment_date', 'appointment_time',
            'reason', 'notes', 'status', 'cancellation_reason',
            # video call
            'meeting_link', 'meeting_room_name', 'meeting_joined_at',
            'has_meeting', 'meeting_was_joined',
            'created_at', 'updated_at',
        ]

    def get_doctor_name(self, obj):
        return f'Dr. {obj.doctor.user.full_name}'

    def get_doctor_phone(self, obj):
        return obj.doctor.user.phone_number

    def get_hospital_name(self, obj):
        return obj.doctor.hospital.hospital_name if obj.doctor.hospital else None

    def get_specialization(self, obj):
        return obj.doctor.specialization

    def get_consultation_fee(self, obj):
        return str(obj.doctor.consultation_fee)


class AppointmentStatusUpdateSerializer(serializers.Serializer):
    """Doctor confirms / rejects / completes. Patient cancels."""
    status              = serializers.ChoiceField(
        choices=['CONFIRMED', 'CANCELLED', 'COMPLETED', 'REJECTED']
    )
    cancellation_reason = serializers.CharField(required=False, allow_blank=True)
    notes               = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs['status'] == 'CANCELLED' and not attrs.get('cancellation_reason'):
            raise serializers.ValidationError(
                {'cancellation_reason': 'Reason required when cancelling.'}
            )
        return attrs


class RescheduleSerializer(serializers.Serializer):
    """Patient reschedules an appointment."""
    appointment_date = serializers.DateField()
    appointment_time = serializers.TimeField()

    def validate_appointment_date(self, value):
        if value < timezone.now().date():
            raise serializers.ValidationError('Date cannot be in the past.')
        return value
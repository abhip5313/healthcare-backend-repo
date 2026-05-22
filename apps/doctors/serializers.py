from rest_framework import serializers
from .models import Doctor, DoctorSlot, DoctorStatus, DoctorLeave
from apps.users.models import User


class DoctorSlotSerializer(serializers.ModelSerializer):
    class Meta:
        model  = DoctorSlot
        fields = ['id', 'day', 'start_time', 'end_time', 'is_active']


class DoctorRegisterSerializer(serializers.ModelSerializer):
    """Doctor registers their profile under a hospital."""
    class Meta:
        model  = Doctor
        fields = [
            'hospital', 'specialization', 'qualification',
            'experience_years', 'license_number',
            'consultation_fee', 'bio', 'profile_photo',
        ]

    def validate_license_number(self, value):
        if Doctor.objects.filter(license_number=value).exists():
            raise serializers.ValidationError(
                'A doctor with this license number already exists.'
            )
        return value

    def validate_hospital(self, value):
        if value and value.status != 'APPROVED':
            raise serializers.ValidationError(
                'Selected hospital is not approved yet.'
            )
        return value

    def create(self, validated_data):
        user   = self.context['request'].user
        doctor = Doctor.objects.create(user=user, **validated_data)
        return doctor


class DoctorUpdateSerializer(serializers.ModelSerializer):
    """Doctor updates own profile. Only AVAILABLE/BUSY — ON_LEAVE set automatically by leave approval."""
    availability_status = serializers.ChoiceField(
        choices=['AVAILABLE', 'BUSY'],
        required=False,
    )

    class Meta:
        model  = Doctor
        fields = [
            'specialization', 'qualification', 'experience_years',
            'consultation_fee', 'bio', 'profile_photo',
            'availability_status', 'signature',
        ]


class DoctorListSerializer(serializers.ModelSerializer):
    """Lightweight — includes blacklist status for hospital admin."""
    full_name           = serializers.CharField(source='user.full_name')
    email               = serializers.CharField(source='user.email')
    hospital_name       = serializers.SerializerMethodField()
    profile_photo_url   = serializers.SerializerMethodField()
    blacklisted_by_name = serializers.SerializerMethodField()

    class Meta:
        model  = Doctor
        fields = [
            'id', 'full_name', 'email',
            'specialization', 'qualification',
            'experience_years', 'consultation_fee',
            'average_rating', 'total_reviews',
            'availability_status', 'status',
            'hospital_name', 'profile_photo_url',

            # Blacklist fields
            'is_blacklisted', 'blacklist_reason',
            'blacklisted_at', 'blacklisted_by_name',
        ]

    def get_hospital_name(self, obj):
        return obj.hospital.hospital_name if obj.hospital else None

    def get_profile_photo_url(self, obj):
        request = self.context.get('request')
        if obj.profile_photo and request:
            return request.build_absolute_uri(obj.profile_photo.url)
        return None

    def get_blacklisted_by_name(self, obj):
        if obj.blacklisted_by:
            return obj.blacklisted_by.full_name
        return None


class DoctorDetailSerializer(serializers.ModelSerializer):
    """Full doctor details."""
    full_name           = serializers.CharField(source='user.full_name')
    email               = serializers.CharField(source='user.email')
    phone_number        = serializers.CharField(source='user.phone_number')
    hospital_name       = serializers.SerializerMethodField()
    hospital_city       = serializers.SerializerMethodField()
    hospital_id         = serializers.SerializerMethodField()
    profile_photo_url   = serializers.SerializerMethodField()
    signature_url       = serializers.SerializerMethodField()
    slots               = DoctorSlotSerializer(many=True, read_only=True)
    blacklisted_by_name = serializers.SerializerMethodField()

    class Meta:
        model  = Doctor
        fields = [
            'id', 'full_name', 'email', 'phone_number',
            'specialization', 'qualification', 'experience_years',
            'license_number', 'consultation_fee', 'bio',
            'profile_photo_url', 'signature_url',
            'availability_status', 'status',
            'average_rating', 'total_reviews',
            'rejection_reason',

            'hospital_id', 'hospital_name', 'hospital_city',

            # Blacklist fields
            'is_blacklisted', 'blacklist_reason',
            'blacklisted_at', 'blacklisted_by_name',

            'slots', 'created_at', 'updated_at',
        ]

    def get_hospital_name(self, obj):
        return obj.hospital.hospital_name if obj.hospital else None

    def get_hospital_city(self, obj):
        return obj.hospital.city if obj.hospital else None

    def get_hospital_id(self, obj):
        return obj.hospital.id if obj.hospital else None

    def get_profile_photo_url(self, obj):
        request = self.context.get('request')
        if obj.profile_photo and request:
            return request.build_absolute_uri(obj.profile_photo.url)
        return None

    def get_signature_url(self, obj):
        request = self.context.get('request')
        if obj.signature and request:
            return request.build_absolute_uri(obj.signature.url)
        return None

    def get_blacklisted_by_name(self, obj):
        if obj.blacklisted_by:
            return obj.blacklisted_by.full_name
        return None


class DoctorApproveRejectSerializer(serializers.Serializer):
    """Hospital Admin approves or rejects a doctor."""
    action           = serializers.ChoiceField(choices=['approve', 'reject'])
    rejection_reason = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs['action'] == 'reject' and not attrs.get('rejection_reason'):
            raise serializers.ValidationError(
                {'rejection_reason': 'Rejection reason is required.'}
            )
        return attrs


class DoctorSlotCreateSerializer(serializers.ModelSerializer):
    """Doctor adds availability slots."""
    class Meta:
        model  = DoctorSlot
        fields = ['id', 'day', 'start_time', 'end_time', 'is_active']

    def validate(self, attrs):
        doctor = self.context['doctor']

        if DoctorSlot.objects.filter(
            doctor=doctor,
            day=attrs['day'],
            start_time=attrs['start_time']
        ).exists():
            raise serializers.ValidationError(
                'Slot already exists for this day and time.'
            )

        if attrs['start_time'] >= attrs['end_time']:
            raise serializers.ValidationError(
                'Start time must be before end time.'
            )

        return attrs


# ─── Leave Serializers ────────────────────────────────────────────────────

class DoctorLeaveSerializer(serializers.ModelSerializer):
    doctor_name     = serializers.CharField(source='doctor.user.full_name', read_only=True)
    reviewed_by_name = serializers.SerializerMethodField()

    class Meta:
        model  = DoctorLeave
        fields = [
            'id', 'doctor_name', 'leave_date', 'reason',
            'status', 'rejection_reason',
            'reviewed_by_name', 'applied_at', 'reviewed_at',
        ]

    def get_reviewed_by_name(self, obj):
        return obj.reviewed_by.full_name if obj.reviewed_by else None


class DoctorLeaveCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model  = DoctorLeave
        fields = ['leave_date', 'reason']

    def validate_leave_date(self, value):
        from django.utils import timezone
        today = timezone.localdate()
        if value < today:
            raise serializers.ValidationError('Leave date cannot be in the past.')

        doctor = self.context['doctor']
        if DoctorLeave.objects.filter(doctor=doctor, leave_date=value).exists():
            raise serializers.ValidationError(
                'You have already applied for leave on this date.'
            )
        return value

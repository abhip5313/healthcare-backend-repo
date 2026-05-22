from rest_framework import serializers
from .models import Hospital, HospitalDocument, HospitalStatus


class HospitalDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model  = HospitalDocument
        fields = ['id', 'document_name', 'document_file', 'uploaded_at']
        read_only_fields = ['uploaded_at']


class HospitalSerializer(serializers.ModelSerializer):
    """Full hospital details — used for read operations."""
    documents    = HospitalDocumentSerializer(many=True, read_only=True)
    admin_email  = serializers.SerializerMethodField()
    admin_name   = serializers.SerializerMethodField()
    logo_url     = serializers.SerializerMethodField()

    class Meta:
        model  = Hospital
        fields = [
            'id', 'hospital_name', 'hospital_type', 'registration_number',
            'description', 'email', 'phone_number', 'landline_number',
            'emergency_contact', 'website', 'address', 'city', 'state',
            'pincode', 'specialties', 'logo', 'logo_url', 'status',
            'rejection_reason', 'admin_email', 'admin_name',
            'documents', 'created_at', 'updated_at',
        ]
        read_only_fields = ['status', 'rejection_reason', 'created_at', 'updated_at']

    def get_admin_email(self, obj):
        return obj.admin.email if obj.admin else None

    def get_admin_name(self, obj):
        return obj.admin.full_name if obj.admin else None

    def get_logo_url(self, obj):
        request = self.context.get('request')
        if obj.logo and request:
            return request.build_absolute_uri(obj.logo.url)
        return None


class HospitalRegisterSerializer(serializers.ModelSerializer):
    """Used when a Hospital Admin registers a new hospital."""
    class Meta:
        model  = Hospital
        fields = [
            'hospital_name', 'hospital_type', 'registration_number',
            'description', 'email', 'phone_number', 'landline_number',
            'emergency_contact', 'website', 'address', 'city', 'state',
            'pincode', 'specialties', 'logo',
        ]

    def validate_registration_number(self, value):
        if Hospital.objects.filter(registration_number=value).exists():
            raise serializers.ValidationError('A hospital with this registration number already exists.')
        return value

    def validate_email(self, value):
        if Hospital.objects.filter(email=value).exists():
            raise serializers.ValidationError('A hospital with this email already exists.')
        return value

    def validate_specialties(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError('Specialties must be a list.')
        return value

    def create(self, validated_data):
        user = self.context['request'].user
        hospital = Hospital.objects.create(admin=user, **validated_data)
        return hospital


class HospitalUpdateSerializer(serializers.ModelSerializer):
    """Hospital Admin can update basic info (not status)."""
    class Meta:
        model  = Hospital
        fields = [
            'hospital_name', 'hospital_type', 'description',
            'phone_number', 'landline_number', 'emergency_contact',
            'website', 'address', 'city', 'state', 'pincode',
            'specialties', 'logo',
        ]


class HospitalListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list views."""
    logo_url = serializers.SerializerMethodField()

    class Meta:
        model  = Hospital
        fields = [
            'id', 'hospital_name', 'hospital_type', 'city', 'state',
            'email', 'phone_number', 'specialties', 'status',
            'logo_url', 'created_at', 'is_blacklisted', 'blacklist_reason',
        ]

    def get_logo_url(self, obj):
        request = self.context.get('request')
        if obj.logo and request:
            return request.build_absolute_uri(obj.logo.url)
        return None


class HospitalApproveRejectSerializer(serializers.Serializer):
    """Super Admin approves or rejects a hospital."""
    action           = serializers.ChoiceField(choices=['approve', 'reject'])
    rejection_reason = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs['action'] == 'reject' and not attrs.get('rejection_reason'):
            raise serializers.ValidationError({'rejection_reason': 'Rejection reason is required.'})
        return attrs


class HospitalDocumentUploadSerializer(serializers.ModelSerializer):
    """Upload verification documents for a hospital."""
    class Meta:
        model  = HospitalDocument
        fields = ['id', 'document_name', 'document_file', 'uploaded_at']
        read_only_fields = ['uploaded_at']
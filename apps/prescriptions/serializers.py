from rest_framework import serializers
from .models import Prescription, MedicalRecord


class MedicineSerializer(serializers.Serializer):
    name         = serializers.CharField(max_length=200)
    dosage       = serializers.CharField(max_length=100)
    duration     = serializers.CharField(max_length=100)
    instructions = serializers.CharField(
        max_length=300, required=False, allow_blank=True, default=''
    )


class PrescriptionCreateSerializer(serializers.ModelSerializer):
    medicines = MedicineSerializer(many=True)

    class Meta:
        model  = Prescription
        fields = [
            'appointment', 'patient', 'diagnosis',
            'medicines', 'instructions', 'follow_up_date',
        ]
        extra_kwargs = {
            'appointment':   {'required': False, 'allow_null': True},
            'follow_up_date':{'required': False, 'allow_null': True},
            'instructions':  {'required': False, 'allow_blank': True},
        }

    def validate_medicines(self, value):
        if not value:
            raise serializers.ValidationError(
                'At least one medicine is required.'
            )
        return value

    def validate_patient(self, value):
        from apps.users.models import UserRole
        if value.role != UserRole.PATIENT:
            raise serializers.ValidationError(
                'Selected user is not a patient.'
            )
        return value

    def create(self, validated_data):
        medicines_data = validated_data.pop('medicines')
        doctor         = self.context['request'].user.doctor_profile
        prescription   = Prescription.objects.create(
            doctor    = doctor,
            medicines = medicines_data,
            **validated_data
        )
        return prescription


class PrescriptionListSerializer(serializers.ModelSerializer):
    doctor_name    = serializers.SerializerMethodField()
    patient_name   = serializers.CharField(source='patient.full_name')
    hospital_name  = serializers.SerializerMethodField()
    medicine_count = serializers.SerializerMethodField()
    doctor_user_id = serializers.IntegerField(source='doctor.user.id', read_only=True)
    patient_user_id = serializers.IntegerField(source='patient.id', read_only=True)

    class Meta:
        model  = Prescription
        fields = [
            'id', 'doctor_name', 'doctor_user_id', 'patient_name', 'patient_user_id',
            'hospital_name', 'diagnosis', 'medicine_count', 'follow_up_date', 'created_at',
        ]

    def get_doctor_name(self, obj):
        return f'Dr. {obj.doctor.user.full_name}'

    def get_hospital_name(self, obj):
        return obj.doctor.hospital.hospital_name if obj.doctor.hospital else None

    def get_medicine_count(self, obj):
        return len(obj.medicines) if obj.medicines else 0


class PrescriptionDetailSerializer(serializers.ModelSerializer):
    doctor_name           = serializers.SerializerMethodField()
    doctor_specialization = serializers.SerializerMethodField()
    hospital_name         = serializers.SerializerMethodField()
    patient_name          = serializers.CharField(source='patient.full_name')
    patient_email         = serializers.CharField(source='patient.email')
    patient_phone         = serializers.CharField(source='patient.phone_number')
    prescription_file_url = serializers.SerializerMethodField()

    class Meta:
        model  = Prescription
        fields = [
            'id', 'doctor_name', 'doctor_specialization', 'hospital_name',
            'patient_name', 'patient_email', 'patient_phone',
            'appointment', 'diagnosis', 'medicines', 'instructions',
            'follow_up_date', 'prescription_file_url', 'created_at',
        ]

    def get_doctor_name(self, obj):
        return f'Dr. {obj.doctor.user.full_name}'

    def get_doctor_specialization(self, obj):
        return obj.doctor.specialization

    def get_hospital_name(self, obj):
        return obj.doctor.hospital.hospital_name if obj.doctor.hospital else None

    def get_prescription_file_url(self, obj):
        request = self.context.get('request')
        if obj.prescription_file and request:
            return request.build_absolute_uri(obj.prescription_file.url)
        return None


class MedicalRecordUploadSerializer(serializers.ModelSerializer):
    class Meta:
        model  = MedicalRecord
        fields = [
            'record_type', 'title', 'description',
            'file', 'record_date', 'doctor',
        ]
        extra_kwargs = {
            'doctor':      {'required': False, 'allow_null': True},
            'description': {'required': False, 'allow_blank': True},
        }

    def create(self, validated_data):
        user   = self.context['request'].user
        record = MedicalRecord.objects.create(
            patient     = user,
            uploaded_by = user,
            **validated_data
        )
        return record


class MedicalRecordListSerializer(serializers.ModelSerializer):
    file_url            = serializers.SerializerMethodField()
    doctor_name         = serializers.SerializerMethodField()
    record_type_display = serializers.CharField(
        source='get_record_type_display'
    )

    class Meta:
        model  = MedicalRecord
        fields = [
            'id', 'title', 'record_type', 'record_type_display',
            'description', 'doctor_name', 'record_date',
            'file_url', 'created_at',
        ]

    def get_file_url(self, obj):
        request = self.context.get('request')
        if obj.file and request:
            return request.build_absolute_uri(obj.file.url)
        return None

    def get_doctor_name(self, obj):
        if obj.doctor:
            return f'Dr. {obj.doctor.user.full_name}'
        return None
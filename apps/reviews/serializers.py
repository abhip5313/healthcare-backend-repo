from rest_framework import serializers
from .models import DoctorReview, HospitalReview


class DoctorReviewCreateSerializer(serializers.ModelSerializer):
    """Patient creates/updates a doctor review."""
    class Meta:
        model  = DoctorReview
        fields = ['doctor', 'appointment', 'rating', 'review', 'is_anonymous']
        extra_kwargs = {
            'appointment': {'required': False, 'allow_null': True},
            'review':      {'required': False, 'allow_blank': True},
        }

    def validate_rating(self, value):
        if not 1 <= value <= 5:
            raise serializers.ValidationError('Rating must be between 1 and 5.')
        return value

    def validate_doctor(self, value):
        if value.status != 'APPROVED':
            raise serializers.ValidationError('Cannot review this doctor.')
        return value

    def create(self, validated_data):
        patient = self.context['request'].user
        # Update or create — one review per patient per doctor
        review, _ = DoctorReview.objects.update_or_create(
            patient=patient,
            doctor=validated_data['doctor'],
            defaults={
                'rating':       validated_data.get('rating'),
                'review':       validated_data.get('review', ''),
                'is_anonymous': validated_data.get('is_anonymous', False),
                'appointment':  validated_data.get('appointment'),
            }
        )
        return review


class DoctorReviewSerializer(serializers.ModelSerializer):
    """Read doctor review."""
    patient_name = serializers.SerializerMethodField()

    class Meta:
        model  = DoctorReview
        fields = [
            'id', 'patient_name', 'rating', 'review',
            'is_anonymous', 'created_at',
        ]

    def get_patient_name(self, obj):
        if obj.is_anonymous:
            return 'Anonymous'
        return obj.patient.full_name


class HospitalReviewCreateSerializer(serializers.ModelSerializer):
    """Patient creates/updates a hospital review."""
    class Meta:
        model  = HospitalReview
        fields = ['hospital', 'rating', 'review', 'is_anonymous']
        extra_kwargs = {
            'review': {'required': False, 'allow_blank': True},
        }

    def validate_rating(self, value):
        if not 1 <= value <= 5:
            raise serializers.ValidationError('Rating must be between 1 and 5.')
        return value

    def create(self, validated_data):
        patient = self.context['request'].user
        review, _ = HospitalReview.objects.update_or_create(
            patient=patient,
            hospital=validated_data['hospital'],
            defaults={
                'rating':       validated_data.get('rating'),
                'review':       validated_data.get('review', ''),
                'is_anonymous': validated_data.get('is_anonymous', False),
            }
        )
        return review


class HospitalReviewSerializer(serializers.ModelSerializer):
    """Read hospital review."""
    patient_name = serializers.SerializerMethodField()

    class Meta:
        model  = HospitalReview
        fields = [
            'id', 'patient_name', 'rating', 'review',
            'is_anonymous', 'created_at',
        ]

    def get_patient_name(self, obj):
        if obj.is_anonymous:
            return 'Anonymous'
        return obj.patient.full_name


class DoctorRatingSummarySerializer(serializers.Serializer):
    """Summary of ratings for a doctor."""
    average_rating = serializers.FloatField()
    total_reviews  = serializers.IntegerField()
    rating_breakdown = serializers.DictField()
    reviews        = DoctorReviewSerializer(many=True)
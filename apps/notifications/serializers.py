from rest_framework import serializers
from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    appointment_id   = serializers.IntegerField(
        source='appointment.id', read_only=True, allow_null=True
    )
    appointment_date = serializers.DateField(
        source='appointment.appointment_date', read_only=True, allow_null=True
    )
    appointment_time = serializers.TimeField(
        source='appointment.appointment_time', read_only=True, allow_null=True
    )

    class Meta:
        model  = Notification
        fields = [
            'id', 'message', 'notif_type', 'is_read',
            'appointment_id', 'appointment_date', 'appointment_time',
            'created_at',
        ]
        read_only_fields = fields
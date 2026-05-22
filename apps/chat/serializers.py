from rest_framework import serializers
from .models import ChatRoom, Message, UserOnlineStatus
from apps.users.models import User


class MessageSerializer(serializers.ModelSerializer):
    sender_name     = serializers.CharField(source='sender.full_name', read_only=True)
    sender_id       = serializers.IntegerField(source='sender.id', read_only=True)
    sender_role     = serializers.CharField(source='sender.role', read_only=True)
    file_url        = serializers.SerializerMethodField()

    class Meta:
        model  = Message
        fields = [
            'id', 'room', 'sender_id', 'sender_name', 'sender_role',
            'msg_type', 'content', 'file_url', 'file_name', 'file_size',
            'prescription_id', 'is_read', 'read_at', 'created_at',
        ]

    def get_file_url(self, obj):
        request = self.context.get('request')
        if obj.file and request:
            return request.build_absolute_uri(obj.file.url)
        return None


class ChatRoomSerializer(serializers.ModelSerializer):
    other_user_name   = serializers.SerializerMethodField()
    other_user_id     = serializers.SerializerMethodField()
    other_user_role   = serializers.SerializerMethodField()
    last_message      = serializers.SerializerMethodField()
    unread_count      = serializers.SerializerMethodField()
    is_online         = serializers.SerializerMethodField()
    last_seen         = serializers.SerializerMethodField()

    class Meta:
        model  = ChatRoom
        fields = [
            'id', 'other_user_id', 'other_user_name', 'other_user_role',
            'last_message', 'unread_count', 'is_online', 'last_seen',
            'created_at', 'updated_at',
        ]

    def _other(self, obj):
        request = self.context.get('request')
        if not request:
            return obj.doctor
        return obj.doctor if request.user == obj.patient else obj.patient

    def get_other_user_name(self, obj):
        other = self._other(obj)
        prefix = 'Dr. ' if other.role == 'DOCTOR' else ''
        return f'{prefix}{other.full_name}'

    def get_other_user_id(self, obj):
        return self._other(obj).id

    def get_other_user_role(self, obj):
        return self._other(obj).role

    def get_last_message(self, obj):
        msg = obj.messages.last()
        if not msg:
            return None
        return {
            'content':    msg.content or f'[{msg.msg_type}]',
            'msg_type':   msg.msg_type,
            'created_at': msg.created_at,
            'sender_id':  msg.sender_id,
        }

    def get_unread_count(self, obj):
        request = self.context.get('request')
        if not request:
            return 0
        return obj.messages.filter(is_read=False).exclude(sender=request.user).count()

    def get_is_online(self, obj):
        other = self._other(obj)
        try:
            return other.online_status.is_online
        except Exception:
            return False

    def get_last_seen(self, obj):
        other = self._other(obj)
        try:
            return other.online_status.last_seen
        except Exception:
            return None
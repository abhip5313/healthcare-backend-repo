from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from django.utils import timezone
from django.db.models import Q

from apps.users.models import User, UserRole
from .models import ChatRoom, Message, UserOnlineStatus
from .serializers import ChatRoomSerializer, MessageSerializer


def _get_or_create_room(patient, doctor):
    room, _ = ChatRoom.objects.get_or_create(patient=patient, doctor=doctor)
    return room


class ChatRoomListView(generics.ListAPIView):
    """
    GET /api/v1/chat/rooms/
    Returns all chat rooms for the current user.
    """
    serializer_class   = ChatRoomSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role == UserRole.PATIENT:
            return ChatRoom.objects.filter(patient=user).select_related(
                'patient', 'doctor', 'patient__online_status', 'doctor__online_status'
            ).prefetch_related('messages')
        elif user.role == UserRole.DOCTOR:
            return ChatRoom.objects.filter(doctor=user).select_related(
                'patient', 'doctor', 'patient__online_status', 'doctor__online_status'
            ).prefetch_related('messages')
        return ChatRoom.objects.none()

    def list(self, request, *args, **kwargs):
        qs         = self.get_queryset()
        serializer = self.get_serializer(qs, many=True, context={'request': request})
        return Response({'success': True, 'data': serializer.data})


class GetOrCreateRoomView(APIView):
    """
    POST /api/v1/chat/room/
    Body: { "doctor_user_id": <id> }   (patient initiates)
          { "patient_user_id": <id> }  (doctor initiates)
    Returns room id.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user

        try:
            if user.role == UserRole.PATIENT:
                doctor_user_id = request.data.get('doctor_user_id')
                if not doctor_user_id:
                    return Response({'success': False, 'message': 'doctor_user_id required.'},
                                    status=status.HTTP_400_BAD_REQUEST)
                try:
                    doctor_user = User.objects.get(id=doctor_user_id, role=UserRole.DOCTOR)
                except User.DoesNotExist:
                    return Response({'success': False, 'message': 'Doctor not found.'},
                                    status=status.HTTP_404_NOT_FOUND)
                room = _get_or_create_room(patient=user, doctor=doctor_user)

            elif user.role == UserRole.DOCTOR:
                patient_user_id = request.data.get('patient_user_id')
                if not patient_user_id:
                    return Response({'success': False, 'message': 'patient_user_id required.'},
                                    status=status.HTTP_400_BAD_REQUEST)
                try:
                    patient_user = User.objects.get(id=patient_user_id, role=UserRole.PATIENT)
                except User.DoesNotExist:
                    return Response({'success': False, 'message': 'Patient not found.'},
                                    status=status.HTTP_404_NOT_FOUND)
                room = _get_or_create_room(patient=patient_user, doctor=user)
            else:
                return Response({'success': False, 'message': 'Only patients and doctors can chat.'},
                                status=status.HTTP_403_FORBIDDEN)

            return Response({'success': True, 'room_id': room.id})

        except Exception as e:
            import traceback
            traceback.print_exc()
            return Response({'success': False, 'message': str(e)},
                            status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class MessageListView(generics.ListAPIView):
    """
    GET /api/v1/chat/rooms/<room_id>/messages/
    Returns messages for a room + marks them as read.
    """
    serializer_class   = MessageSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        room_id = self.kwargs['room_id']
        user    = self.request.user
        try:
            room = ChatRoom.objects.get(
                Q(id=room_id) & (Q(patient=user) | Q(doctor=user))
            )
        except ChatRoom.DoesNotExist:
            return Message.objects.none()

        # Mark messages sent by other person as read
        room.messages.filter(is_read=False).exclude(sender=user).update(
            is_read=True, read_at=timezone.now()
        )
        return room.messages.select_related('sender')

    def list(self, request, *args, **kwargs):
        qs         = self.get_queryset()
        serializer = self.get_serializer(qs, many=True, context={'request': request})
        return Response({'success': True, 'data': serializer.data})


class SendFileMessageView(APIView):
    """
    POST /api/v1/chat/rooms/<room_id>/send-file/
    Handles file / image / voice uploads via HTTP, then broadcasts via WebSocket.
    """
    permission_classes = [IsAuthenticated]
    parser_classes     = [MultiPartParser, FormParser]

    def post(self, request, room_id):
        user = request.user
        try:
            room = ChatRoom.objects.get(
                Q(id=room_id) & (Q(patient=user) | Q(doctor=user))
            )
        except ChatRoom.DoesNotExist:
            return Response({'success': False, 'message': 'Room not found.'},
                            status=status.HTTP_404_NOT_FOUND)

        file     = request.FILES.get('file')
        msg_type = request.data.get('msg_type', 'FILE').upper()

        if not file:
            return Response({'success': False, 'message': 'No file provided.'},
                            status=status.HTTP_400_BAD_REQUEST)

        if msg_type not in ['FILE', 'IMAGE', 'VOICE']:
            msg_type = 'FILE'

        msg = Message.objects.create(
            room      = room,
            sender    = user,
            msg_type  = msg_type,
            content   = request.data.get('content', ''),
            file      = file,
            file_name = file.name,
            file_size = file.size,
        )

        # Update room timestamp
        room.save(update_fields=['updated_at'])

        serializer = MessageSerializer(msg, context={'request': request})
        msg_data   = serializer.data

        # ── Broadcast via WebSocket so the OTHER user sees it in real-time ──
        try:
            from channels.layers import get_channel_layer
            from asgiref.sync import async_to_sync

            channel_layer = get_channel_layer()
            room_group    = f'chat_{room_id}'

            async_to_sync(channel_layer.group_send)(
                room_group,
                {
                    'type':            'chat_message',
                    'id':              msg_data['id'],
                    'sender_id':       msg_data['sender_id'],
                    'sender_name':     msg_data['sender_name'],
                    'sender_role':     msg_data['sender_role'],
                    'msg_type':        msg_data['msg_type'],
                    'content':         msg_data['content'] or '',
                    'file_url':        msg_data['file_url'],
                    'file_name':       msg_data['file_name'],
                    'file_size':       msg_data['file_size'],
                    'prescription_id': None,
                    'is_read':         msg_data['is_read'],
                    'created_at':      str(msg_data['created_at']),
                }
            )
        except Exception as e:
            # WebSocket broadcast failure should not break the HTTP response
            import traceback
            traceback.print_exc()

        return Response({'success': True, 'data': msg_data},
                        status=status.HTTP_201_CREATED)


class MarkReadView(APIView):
    """
    POST /api/v1/chat/rooms/<room_id>/mark-read/
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, room_id):
        user = request.user
        try:
            room = ChatRoom.objects.get(
                Q(id=room_id) & (Q(patient=user) | Q(doctor=user))
            )
        except ChatRoom.DoesNotExist:
            return Response({'success': False, 'message': 'Room not found.'},
                            status=status.HTTP_404_NOT_FOUND)

        updated = room.messages.filter(is_read=False).exclude(sender=user).update(
            is_read=True, read_at=timezone.now()
        )
        return Response({'success': True, 'marked_read': updated})


class TotalUnreadView(APIView):
    """
    GET /api/v1/chat/unread-count/
    Total unread messages across all rooms.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if user.role == UserRole.PATIENT:
            rooms = ChatRoom.objects.filter(patient=user)
        elif user.role == UserRole.DOCTOR:
            rooms = ChatRoom.objects.filter(doctor=user)
        else:
            return Response({'success': True, 'unread_count': 0})

        count = Message.objects.filter(
            room__in=rooms, is_read=False
        ).exclude(sender=user).count()

        return Response({'success': True, 'unread_count': count})
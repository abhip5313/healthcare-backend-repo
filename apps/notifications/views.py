from rest_framework.views import APIView
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .models import Notification
from .serializers import NotificationSerializer


class NotificationListView(ListAPIView):
    """
    GET /api/v1/notifications/
    Returns all notifications for the logged-in user (newest first).
    Frontend can poll this every 30 seconds.
    """
    serializer_class   = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(
            user=self.request.user
        ).select_related('appointment')[:50]   # last 50 notifications

    def list(self, request, *args, **kwargs):
        qs         = self.get_queryset()
        serializer = self.get_serializer(qs, many=True)
        return Response({
            'success': True,
            'unread_count': qs.filter(is_read=False).count(),
            'data': serializer.data,
        })


class UnreadNotificationCountView(APIView):
    """
    GET /api/v1/notifications/unread-count/
    Lightweight endpoint — frontend polls every 30 s for badge count.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        count = Notification.objects.filter(
            user=request.user, is_read=False
        ).count()
        return Response({'success': True, 'unread_count': count})


class MarkNotificationsReadView(APIView):
    """
    POST /api/v1/notifications/mark-read/
    Body: { "ids": [1, 2, 3] }  — mark specific notifications as read.
    Body: {}                     — mark ALL as read.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        ids = request.data.get('ids')
        qs  = Notification.objects.filter(user=request.user)
        if ids:
            qs = qs.filter(id__in=ids)
        updated = qs.update(is_read=True)
        return Response({
            'success': True,
            'message': f'{updated} notification(s) marked as read.',
        })
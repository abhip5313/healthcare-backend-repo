from django.urls import path
from .views import (
    ChatRoomListView,
    GetOrCreateRoomView,
    MessageListView,
    SendFileMessageView,
    MarkReadView,
    TotalUnreadView,
)

urlpatterns = [
    path('rooms/',                              ChatRoomListView.as_view(),     name='chat-rooms'),
    path('room/',                               GetOrCreateRoomView.as_view(),  name='chat-get-or-create'),
    path('rooms/<int:room_id>/messages/',       MessageListView.as_view(),      name='chat-messages'),
    path('rooms/<int:room_id>/send-file/',      SendFileMessageView.as_view(),  name='chat-send-file'),
    path('rooms/<int:room_id>/mark-read/',      MarkReadView.as_view(),         name='chat-mark-read'),
    path('unread-count/',                       TotalUnreadView.as_view(),      name='chat-unread'),
]
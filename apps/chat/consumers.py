import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone
from django.db.models import Q

from apps.chat.models import ChatRoom, Message, UserOnlineStatus
from apps.users.models import User


class ChatConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        self.room_id    = self.scope['url_route']['kwargs']['room_id']
        self.room_group = f'chat_{self.room_id}'
        self.user       = self.scope.get('user')

        # Auth check
        if not self.user or not self.user.is_authenticated:
            await self.close()
            return

        # Verify user belongs to this room
        allowed = await self._check_room_access()
        if not allowed:
            await self.close()
            return

        # ✅ FIX 1: accept() आधी करायला हवं, मग group_add
        # नाहीतर group मध्ये join होण्याआधीच messages येऊ शकतात
        await self.accept()

        # Join room group
        await self.channel_layer.group_add(self.room_group, self.channel_name)

        # Mark user online
        await self._set_online(True)

        # Notify others user is online
        await self.channel_layer.group_send(
            self.room_group,
            {
                'type':    'user_status',
                'user_id': self.user.id,
                'online':  True,
            }
        )

    async def disconnect(self, close_code):
        if hasattr(self, 'room_group'):
            await self._set_online(False)

            await self.channel_layer.group_send(
                self.room_group,
                {
                    'type':      'user_status',
                    'user_id':   self.user.id,
                    'online':    False,
                    'last_seen': timezone.now().isoformat(),
                }
            )

            await self.channel_layer.group_discard(self.room_group, self.channel_name)

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
        except Exception:
            return

        action = data.get('action', 'message')

        if action == 'message':
            await self._handle_text_message(data)

        elif action == 'typing':
            await self.channel_layer.group_send(
                self.room_group,
                {
                    'type':    'typing_indicator',
                    'user_id': self.user.id,
                    'typing':  data.get('typing', False),
                }
            )

        elif action == 'mark_read':
            await self._mark_read()
            await self.channel_layer.group_send(
                self.room_group,
                {
                    'type':    'messages_read',
                    'user_id': self.user.id,
                }
            )

        elif action == 'prescription':
            await self._handle_prescription_message(data)

    # ── Handlers ─────────────────────────────────────────────────────

    async def _handle_text_message(self, data):
        content = data.get('content', '').strip()
        if not content:
            return

        msg = await self._save_message(
            msg_type='TEXT',
            content=content,
        )
        await self._broadcast_message(msg)

    async def _handle_prescription_message(self, data):
        prescription_id = data.get('prescription_id')
        content         = data.get('content', 'Shared a prescription')
        if not prescription_id:
            return

        msg = await self._save_message(
            msg_type='PRESCRIPTION',
            content=content,
            prescription_id=prescription_id,
        )
        await self._broadcast_message(msg)

    async def _broadcast_message(self, msg):
        await self.channel_layer.group_send(
            self.room_group,
            {
                'type':            'chat_message',
                'id':              msg['id'],
                'sender_id':       msg['sender_id'],
                'sender_name':     msg['sender_name'],
                'sender_role':     msg['sender_role'],
                'msg_type':        msg['msg_type'],
                'content':         msg['content'],
                'file_url':        msg.get('file_url'),
                'file_name':       msg.get('file_name'),
                'file_size':       msg.get('file_size'),
                'prescription_id': msg.get('prescription_id'),
                'is_read':         msg['is_read'],
                'created_at':      msg['created_at'],
            }
        )

    # ── Event senders ─────────────────────────────────────────────────

    async def chat_message(self, event):
        # ✅ FIX 2: Sender ला duplicate नको — temp message आधीच दाखवलं आहे frontend वर
        # दोघांनाही पाठवतो (sender + receiver) पण frontend dedup करेल
        await self.send(text_data=json.dumps({
            'event':           'message',
            'id':              event['id'],
            'sender_id':       event['sender_id'],
            'sender_name':     event['sender_name'],
            'sender_role':     event['sender_role'],
            'msg_type':        event['msg_type'],
            'content':         event['content'],
            'file_url':        event.get('file_url'),
            'file_name':       event.get('file_name'),
            'file_size':       event.get('file_size'),
            'prescription_id': event.get('prescription_id'),
            'is_read':         event['is_read'],
            'created_at':      event['created_at'],
        }))

    async def typing_indicator(self, event):
        if event['user_id'] != self.user.id:
            await self.send(text_data=json.dumps({
                'event':   'typing',
                'user_id': event['user_id'],
                'typing':  event['typing'],
            }))

    async def messages_read(self, event):
        if event['user_id'] != self.user.id:
            await self.send(text_data=json.dumps({
                'event':   'messages_read',
                'user_id': event['user_id'],
            }))

    async def user_status(self, event):
        if event['user_id'] != self.user.id:
            await self.send(text_data=json.dumps({
                'event':     'user_status',
                'user_id':   event['user_id'],
                'online':    event['online'],
                'last_seen': event.get('last_seen'),
            }))

    # ── DB helpers ────────────────────────────────────────────────────

    @database_sync_to_async
    def _check_room_access(self):
        return ChatRoom.objects.filter(
            Q(id=self.room_id) & (Q(patient=self.user) | Q(doctor=self.user))
        ).exists()

    @database_sync_to_async
    def _save_message(self, msg_type, content, prescription_id=None):
        room = ChatRoom.objects.get(id=self.room_id)
        msg  = Message.objects.create(
            room            = room,
            sender          = self.user,
            msg_type        = msg_type,
            content         = content,
            prescription_id = prescription_id,
        )
        room.save(update_fields=['updated_at'])
        return {
            'id':              msg.id,
            'sender_id':       self.user.id,
            'sender_name':     self.user.full_name,
            'sender_role':     self.user.role,
            'msg_type':        msg.msg_type,
            'content':         msg.content,
            'file_url':        None,
            'file_name':       msg.file_name,
            'file_size':       msg.file_size,
            'prescription_id': msg.prescription_id,
            'is_read':         msg.is_read,
            'created_at':      msg.created_at.isoformat(),
        }

    @database_sync_to_async
    def _mark_read(self):
        room = ChatRoom.objects.get(id=self.room_id)
        room.messages.filter(is_read=False).exclude(sender=self.user).update(
            is_read=True, read_at=timezone.now()
        )

    @database_sync_to_async
    def _set_online(self, online):
        UserOnlineStatus.objects.update_or_create(
            user=self.user,
            defaults={'is_online': online},
        )
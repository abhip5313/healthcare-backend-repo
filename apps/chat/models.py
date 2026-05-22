from django.db import models
from apps.users.models import User


class ChatRoom(models.Model):
    """One chat room per patient-doctor pair."""
    patient = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='patient_rooms'
    )
    doctor = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='doctor_rooms'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'chat_rooms'
        unique_together = ['patient', 'doctor']
        ordering = ['-updated_at']

    def __str__(self):
        return f'{self.patient.full_name} ↔ Dr.{self.doctor.full_name}'


class Message(models.Model):
    class MessageType(models.TextChoices):
        TEXT         = 'TEXT',         'Text'
        FILE         = 'FILE',         'File'
        IMAGE        = 'IMAGE',        'Image'
        VOICE        = 'VOICE',        'Voice'
        PRESCRIPTION = 'PRESCRIPTION', 'Prescription'

    room      = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name='messages')
    sender    = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    msg_type  = models.CharField(max_length=20, choices=MessageType.choices, default=MessageType.TEXT)

    # Content
    content   = models.TextField(blank=True)
    file      = models.FileField(upload_to='chat/files/', null=True, blank=True)
    file_name = models.CharField(max_length=255, blank=True)
    file_size = models.PositiveIntegerField(null=True, blank=True)

    # Prescription attachment
    prescription_id = models.IntegerField(null=True, blank=True)

    # Read status
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'chat_messages'
        ordering = ['created_at']

    def __str__(self):
        return f'[{self.msg_type}] {self.sender.full_name}: {self.content[:40]}'


class UserOnlineStatus(models.Model):
    user      = models.OneToOneField(User, on_delete=models.CASCADE, related_name='online_status')
    is_online = models.BooleanField(default=False)
    last_seen = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'user_online_status'

    def __str__(self):
        return f'{self.user.full_name} — {"Online" if self.is_online else "Offline"}'
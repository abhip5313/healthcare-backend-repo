"""
Celery Application Setup
Run workers:
  celery -A core worker -l info
  celery -A core beat   -l info    (for scheduled meeting reminders)
"""
import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')

app = Celery('healthcare_platform')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()
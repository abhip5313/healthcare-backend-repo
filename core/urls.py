"""
Root URL Configuration for Healthcare Platform
"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView

urlpatterns = [
    # Admin
    path('admin/', admin.site.urls),

    # API Schema & Docs
    path('api/schema/', SpectacularAPIView.as_view(),                        name='schema'),
    path('api/docs/',   SpectacularSwaggerView.as_view(url_name='schema'),   name='swagger-ui'),
    path('api/redoc/',  SpectacularRedocView.as_view(url_name='schema'),     name='redoc'),

    # API v1 Routes
    path('api/v1/auth/',          include('apps.users.urls')),
    path('api/v1/hospitals/',     include('apps.hospitals.urls')),
    path('api/v1/doctors/',       include('apps.doctors.urls')),
    path('api/v1/patients/',      include('apps.patients.urls')),
    path('api/v1/appointments/',  include('apps.appointments.urls')),
    path('api/v1/prescriptions/', include('apps.prescriptions.urls')),
    path('api/v1/reviews/',       include('apps.reviews.urls')),
    path('api/v1/chat/',          include('apps.chat.urls')),
    path('api/v1/notifications/', include('apps.notifications.urls')),   # NEW
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
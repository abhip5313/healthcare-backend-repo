from django.urls import path
from .views import (
    BookAppointmentView,
    PatientAppointmentListView,
    DoctorAppointmentListView,
    AppointmentDetailView,
    AppointmentStatusUpdateView,
    RescheduleAppointmentView,
    HospitalAdminAppointmentListView,
    JoinMeetingView,
    AppointmentStatsView,
    DoctorPatientListView,
    DoctorPatientDetailView,
)

urlpatterns = [
    # Patient
    path('book/',                BookAppointmentView.as_view(),        name='book-appointment'),
    path('my-appointments/',     PatientAppointmentListView.as_view(),  name='patient-appointments'),
    path('<int:pk>/reschedule/', RescheduleAppointmentView.as_view(),   name='reschedule-appointment'),

    # Doctor
    path('doctor-appointments/', DoctorAppointmentListView.as_view(),   name='doctor-appointments'),
    # Hospital Admin
    path('hospital-appointments/',  HospitalAdminAppointmentListView.as_view(),   name='hospital-appointments'),    

    # Doctor → My Patients
    path('my-patients/',                    DoctorPatientListView.as_view(),   name='doctor-patient-list'),
    path('my-patients/<int:patient_id>/',   DoctorPatientDetailView.as_view(), name='doctor-patient-detail'),

    # Both
    path('<int:pk>/',                AppointmentDetailView.as_view(),       name='appointment-detail'),
    path('<int:pk>/update-status/',  AppointmentStatusUpdateView.as_view(), name='appointment-status'),
    path('<int:pk>/join-meeting/',   JoinMeetingView.as_view(),             name='join-meeting'),

    # Stats
    path('stats/',               AppointmentStatsView.as_view(),        name='appointment-stats'),
]
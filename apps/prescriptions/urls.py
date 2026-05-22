from django.urls import path
from .views import (
    PrescriptionCreateView,
    PatientPrescriptionListView,
    DoctorPrescriptionListView,
    PrescriptionDetailView,
    MedicalRecordUploadView,
    PrescriptionPDFView,
    PatientMedicalRecordListView,
    DoctorPatientRecordsView,
    MedicalRecordDeleteView,
)

urlpatterns = [
    # Prescriptions
    path('create/',                  PrescriptionCreateView.as_view(),         name='prescription-create'),
    path('my-prescriptions/',        PatientPrescriptionListView.as_view(),     name='patient-prescriptions'),
    path('doctor-prescriptions/',    DoctorPrescriptionListView.as_view(),      name='doctor-prescriptions'),
    path('<int:pk>/',                PrescriptionDetailView.as_view(),          name='prescription-detail'),
    path('<int:pk>/download-pdf/',PrescriptionPDFView.as_view(),           name='prescription-pdf'),  # ← NEW

    # Medical Records
    path('records/',                 PatientMedicalRecordListView.as_view(),    name='medical-records'),
    path('records/upload/',          MedicalRecordUploadView.as_view(),         name='record-upload'),
    path('records/<int:pk>/',        MedicalRecordDeleteView.as_view(),         name='record-delete'),
    path('records/patient/<int:patient_id>/', DoctorPatientRecordsView.as_view(), name='patient-records'),
]
from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from django.http import HttpResponse
from .pdf_generator import generate_prescription_pdf

from apps.users.permissions import IsDoctor, IsPatient
from apps.users.models import UserRole
from .models import Prescription, MedicalRecord
from .serializers import (
    PrescriptionCreateSerializer,
    PrescriptionListSerializer,
    PrescriptionDetailSerializer,
    MedicalRecordUploadSerializer,
    MedicalRecordListSerializer,
)


# ══════════════════════════════════════════════════════════════════
# PRESCRIPTION VIEWS
# ══════════════════════════════════════════════════════════════════

class PrescriptionCreateView(generics.CreateAPIView):
    """
    POST /api/v1/prescriptions/create/
    Doctor creates a prescription for a patient.
    """
    serializer_class   = PrescriptionCreateSerializer
    permission_classes = [IsAuthenticated, IsDoctor]
    parser_classes     = [JSONParser, MultiPartParser, FormParser]  # JSON first

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        prescription = serializer.save()
        return Response({
            'success': True,
            'message': 'Prescription created successfully.',
            'data': PrescriptionDetailSerializer(
                prescription, context={'request': request}
            ).data
        }, status=status.HTTP_201_CREATED)


class PatientPrescriptionListView(generics.ListAPIView):
    """
    GET /api/v1/prescriptions/my-prescriptions/
    Patient sees their prescriptions.
    """
    serializer_class   = PrescriptionListSerializer
    permission_classes = [IsAuthenticated, IsPatient]

    def get_queryset(self):
        return Prescription.objects.filter(
            patient=self.request.user
        ).select_related('doctor__user', 'doctor__hospital', 'patient')

    def list(self, request, *args, **kwargs):
        queryset   = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'success': True,
            'count': queryset.count(),
            'data': serializer.data
        })


class DoctorPrescriptionListView(generics.ListAPIView):
    """
    GET /api/v1/prescriptions/doctor-prescriptions/
    Doctor sees prescriptions they wrote.
    """
    serializer_class   = PrescriptionListSerializer
    permission_classes = [IsAuthenticated, IsDoctor]

    def get_queryset(self):
        try:
            return Prescription.objects.filter(
                doctor=self.request.user.doctor_profile
            ).select_related('doctor__user', 'doctor__hospital', 'patient')
        except Exception:
            return Prescription.objects.none()

    def list(self, request, *args, **kwargs):
        queryset   = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'success': True,
            'count': queryset.count(),
            'data': serializer.data
        })


class PrescriptionDetailView(generics.RetrieveAPIView):
    """
    GET /api/v1/prescriptions/<id>/
    Patient or Doctor views a prescription.
    """
    serializer_class   = PrescriptionDetailSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role == UserRole.PATIENT:
            return Prescription.objects.filter(patient=user)
        elif user.role == UserRole.DOCTOR:
            try:
                return Prescription.objects.filter(
                    doctor=user.doctor_profile
                )
            except Exception:
                return Prescription.objects.none()
        return Prescription.objects.none()

    def retrieve(self, request, *args, **kwargs):
        instance   = self.get_object()
        serializer = self.get_serializer(instance, context={'request': request})
        return Response({'success': True, 'data': serializer.data})


# ══════════════════════════════════════════════════════════════════
# MEDICAL RECORD VIEWS
# ══════════════════════════════════════════════════════════════════

class MedicalRecordUploadView(generics.CreateAPIView):
    """
    POST /api/v1/prescriptions/records/upload/
    Patient uploads a medical record.
    """
    serializer_class   = MedicalRecordUploadSerializer
    permission_classes = [IsAuthenticated, IsPatient]
    parser_classes     = [MultiPartParser, FormParser]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record = serializer.save()
        return Response({
            'success': True,
            'message': 'Medical record uploaded successfully.',
            'data': MedicalRecordListSerializer(
                record, context={'request': request}
            ).data
        }, status=status.HTTP_201_CREATED)


class PatientMedicalRecordListView(generics.ListAPIView):
    """
    GET /api/v1/prescriptions/records/
    Patient sees their medical records.
    """
    serializer_class   = MedicalRecordListSerializer
    permission_classes = [IsAuthenticated, IsPatient]

    def get_queryset(self):
        qs          = MedicalRecord.objects.filter(patient=self.request.user)
        record_type = self.request.query_params.get('record_type')
        if record_type:
            qs = qs.filter(record_type=record_type)
        return qs.select_related('doctor__user', 'patient')

    def list(self, request, *args, **kwargs):
        queryset   = self.get_queryset()
        serializer = self.get_serializer(
            queryset, many=True, context={'request': request}
        )
        return Response({
            'success': True,
            'count': queryset.count(),
            'data': serializer.data
        })


class DoctorPatientRecordsView(generics.ListAPIView):
    """
    GET /api/v1/prescriptions/records/patient/<patient_id>/
    Doctor views a specific patient's records.
    """
    serializer_class   = MedicalRecordListSerializer
    permission_classes = [IsAuthenticated, IsDoctor]

    def get_queryset(self):
        patient_id = self.kwargs.get('patient_id')
        return MedicalRecord.objects.filter(
            patient_id=patient_id
        ).select_related('doctor__user', 'patient')

    def list(self, request, *args, **kwargs):
        queryset   = self.get_queryset()
        serializer = self.get_serializer(
            queryset, many=True, context={'request': request}
        )
        return Response({
            'success': True,
            'count': queryset.count(),
            'data': serializer.data
        })


class MedicalRecordDeleteView(generics.DestroyAPIView):
    """
    DELETE /api/v1/prescriptions/records/<id>/
    Patient deletes their own record.
    """
    permission_classes = [IsAuthenticated, IsPatient]

    def get_queryset(self):
        return MedicalRecord.objects.filter(patient=self.request.user)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.file.delete(save=False)  # delete file from storage
        instance.delete()
        return Response({
            'success': True,
            'message': 'Medical record deleted.'
        })
    
class PrescriptionPDFView(APIView):
    
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        # Permission check
        user = request.user
        try:
            if user.role == UserRole.PATIENT:
                prescription = Prescription.objects.get(
                    pk=pk, patient=user
                )
            elif user.role == UserRole.DOCTOR:
                prescription = Prescription.objects.get(
                    pk=pk, doctor=user.doctor_profile
                )
            else:
                return Response(
                    {'success': False, 'message': 'Permission denied.'},
                    status=status.HTTP_403_FORBIDDEN
                )
        except Prescription.DoesNotExist:
            return Response(
                {'success': False, 'message': 'Prescription not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

        try:
            buffer   = generate_prescription_pdf(prescription)
            filename = f'prescription_{prescription.id}_{prescription.patient.full_name.replace(" ", "_")}.pdf'

            response = HttpResponse(
                buffer.getvalue(),
                content_type='application/pdf'
            )
            response['Content-Disposition'] = (
                f'attachment; filename="{filename}"'
            )
            return response
        except Exception as e:
            return Response(
                {'success': False, 'message': f'PDF generation failed: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny

from apps.users.permissions import IsPatient
from apps.doctors.models import Doctor
from apps.hospitals.models import Hospital
from .models import DoctorReview, HospitalReview
from .serializers import (
    DoctorReviewCreateSerializer,
    DoctorReviewSerializer,
    HospitalReviewCreateSerializer,
    HospitalReviewSerializer,
)


# ── 1. Doctor Reviews ────────────────────────────────────────────────────────

class DoctorReviewCreateView(generics.CreateAPIView):
    """
    POST /api/v1/reviews/doctor/
    Patient submits or updates a doctor review.
    """
    serializer_class   = DoctorReviewCreateSerializer
    permission_classes = [IsAuthenticated, IsPatient]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = serializer.save()
        return Response({
            'success': True,
            'message': 'Review submitted successfully!',
            'data':    DoctorReviewSerializer(review).data
        }, status=status.HTTP_201_CREATED)


class DoctorReviewListView(generics.ListAPIView):
    """
    GET /api/v1/reviews/doctor/<doctor_id>/
    Anyone can view reviews for a doctor.
    """
    serializer_class   = DoctorReviewSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        doctor_id = self.kwargs.get('doctor_id')
        return DoctorReview.objects.filter(
            doctor_id=doctor_id
        ).select_related('patient')

    def list(self, request, *args, **kwargs):
        doctor_id = self.kwargs.get('doctor_id')
        queryset  = self.get_queryset()

        # Rating breakdown
        breakdown = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        for r in queryset:
            breakdown[r.rating] = breakdown.get(r.rating, 0) + 1

        total   = queryset.count()
        avg     = (
            sum(r.rating for r in queryset) / total
            if total > 0 else 0
        )

        # My review (if logged in patient)
        my_review = None
        if request.user.is_authenticated and request.user.role == 'PATIENT':
            mine = queryset.filter(patient=request.user).first()
            if mine:
                my_review = DoctorReviewSerializer(mine).data

        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'success':    True,
            'summary': {
                'average_rating':  round(avg, 1),
                'total_reviews':   total,
                'breakdown':       breakdown,
            },
            'my_review':  my_review,
            'data':       serializer.data,
        })


class DoctorReviewDeleteView(generics.DestroyAPIView):
    """
    DELETE /api/v1/reviews/doctor/<id>/delete/
    Patient deletes their own review.
    """
    permission_classes = [IsAuthenticated, IsPatient]

    def get_queryset(self):
        return DoctorReview.objects.filter(patient=self.request.user)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.delete()
        return Response({
            'success': True,
            'message': 'Review deleted.'
        })


# ── 2. Hospital Reviews ──────────────────────────────────────────────────────

class HospitalReviewCreateView(generics.CreateAPIView):
    """
    POST /api/v1/reviews/hospital/
    Patient submits or updates a hospital review.
    """
    serializer_class   = HospitalReviewCreateSerializer
    permission_classes = [IsAuthenticated, IsPatient]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = serializer.save()
        return Response({
            'success': True,
            'message': 'Hospital review submitted!',
            'data':    HospitalReviewSerializer(review).data
        }, status=status.HTTP_201_CREATED)


class HospitalReviewListView(generics.ListAPIView):
    """
    GET /api/v1/reviews/hospital/<hospital_id>/
    Anyone can view hospital reviews.
    """
    serializer_class   = HospitalReviewSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        hospital_id = self.kwargs.get('hospital_id')
        return HospitalReview.objects.filter(
            hospital_id=hospital_id
        ).select_related('patient')

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        total    = queryset.count()
        avg      = (
            sum(r.rating for r in queryset) / total
            if total > 0 else 0
        )

        breakdown = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        for r in queryset:
            breakdown[r.rating] = breakdown.get(r.rating, 0) + 1

        my_review = None
        if request.user.is_authenticated and request.user.role == 'PATIENT':
            mine = queryset.filter(patient=request.user).first()
            if mine:
                my_review = HospitalReviewSerializer(mine).data

        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'success': True,
            'summary': {
                'average_rating': round(avg, 1),
                'total_reviews':  total,
                'breakdown':      breakdown,
            },
            'my_review': my_review,
            'data':      serializer.data,
        })


class HospitalReviewDeleteView(generics.DestroyAPIView):
    """
    DELETE /api/v1/reviews/hospital/<id>/delete/
    """
    permission_classes = [IsAuthenticated, IsPatient]

    def get_queryset(self):
        return HospitalReview.objects.filter(patient=self.request.user)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.delete()
        return Response({'success': True, 'message': 'Review deleted.'})
from django.urls import path
from .views import (
    DoctorReviewCreateView,
    DoctorReviewListView,
    DoctorReviewDeleteView,
    HospitalReviewCreateView,
    HospitalReviewListView,
    HospitalReviewDeleteView,
)

urlpatterns = [
    # Doctor Reviews
    path('doctor/',                    DoctorReviewCreateView.as_view(),  name='doctor-review-create'),
    path('doctor/<int:doctor_id>/',    DoctorReviewListView.as_view(),    name='doctor-review-list'),
    path('doctor/<int:pk>/delete/',    DoctorReviewDeleteView.as_view(),  name='doctor-review-delete'),

    # Hospital Reviews
    path('hospital/',                  HospitalReviewCreateView.as_view(),name='hospital-review-create'),
    path('hospital/<int:hospital_id>/',HospitalReviewListView.as_view(),  name='hospital-review-list'),
    path('hospital/<int:pk>/delete/',  HospitalReviewDeleteView.as_view(),name='hospital-review-delete'),
]
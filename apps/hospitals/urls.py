from django.urls import path
from .views import (
    HospitalRegisterView,
    HospitalListView,
    HospitalDetailView,
    MyHospitalView,
    HospitalApproveRejectView,
    HospitalPendingListView,
    HospitalDocumentUploadView,
    HospitalStatsView,
    HospitalBlacklistView,
)

urlpatterns = [
    # Public
    path('', HospitalListView.as_view(), name='hospital-list'),
    path('<int:pk>/', HospitalDetailView.as_view(), name='hospital-detail'),

    # Hospital Admin
    path('register/', HospitalRegisterView.as_view(), name='hospital-register'),
    path('my-hospital/', MyHospitalView.as_view(), name='my-hospital'),
    path('my-hospital/documents/', HospitalDocumentUploadView.as_view(), name='hospital-doc-upload'),

    # Super Admin — Approve/Reject/Stats
    path('pending/', HospitalPendingListView.as_view(), name='hospital-pending'),
    path('stats/', HospitalStatsView.as_view(), name='hospital-stats'),
    path('<int:pk>/approve-reject/', HospitalApproveRejectView.as_view(), name='hospital-approve-reject'),

    # Super Admin — Blacklist / Unblacklist
    path('<int:pk>/blacklist/',   HospitalBlacklistView.as_view(), {'action': 'blacklist'},   name='hospital-blacklist'),
    path('<int:pk>/unblacklist/', HospitalBlacklistView.as_view(), {'action': 'unblacklist'}, name='hospital-unblacklist'),
]
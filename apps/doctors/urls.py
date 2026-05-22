from django.urls import path
from .views import (
    DoctorRegisterView,
    MyDoctorProfileView,
    DoctorListView,
    DoctorDetailView,
    DoctorApproveRejectView,
    HospitalDoctorListView,
    DoctorSlotView,
    DoctorSlotDeleteView,
    PendingDoctorListView,
    DoctorStatsView,
    DoctorSignatureUploadView,
)
from .blacklist_views import (
    DoctorBlacklistView,
    DoctorUnblacklistView,
    HospitalDoctorManagementView,
)
from .leave_views import (
    DoctorLeaveView,
    DoctorLeaveDeleteView,
    AdminLeaveListView,
    AdminLeaveActionView,
)

urlpatterns = [
    # Public
    path('',        DoctorListView.as_view(),   name='doctor-list'),
    path('<int:pk>/', DoctorDetailView.as_view(), name='doctor-detail'),

    # Doctor
    path('register/',    DoctorRegisterView.as_view(),    name='doctor-register'),
    path('my-profile/',  MyDoctorProfileView.as_view(),   name='doctor-my-profile'),

    path('upload-signature/', DoctorSignatureUploadView.as_view(), name='doctor-upload-signature'),

    path('slots/',          DoctorSlotView.as_view(),         name='doctor-slots'),
    path('slots/<int:pk>/', DoctorSlotDeleteView.as_view(),   name='doctor-slot-delete'),

    # Doctor Leave
    path('leaves/',          DoctorLeaveView.as_view(),       name='doctor-leaves'),
    path('leaves/<int:pk>/', DoctorLeaveDeleteView.as_view(), name='doctor-leave-delete'),

    # Hospital Admin
    path('hospital-doctors/', HospitalDoctorListView.as_view(),       name='hospital-doctor-list'),
    path('pending/',           PendingDoctorListView.as_view(),        name='doctor-pending'),
    path('manage/',            HospitalDoctorManagementView.as_view(), name='doctor-manage'),
    path('<int:pk>/approve-reject/', DoctorApproveRejectView.as_view(), name='doctor-approve-reject'),
    path('<int:pk>/blacklist/',      DoctorBlacklistView.as_view(),     name='doctor-blacklist'),
    path('<int:pk>/unblacklist/',    DoctorUnblacklistView.as_view(),   name='doctor-unblacklist'),

    # Hospital Admin — Leave Management
    path('admin/leaves/',                  AdminLeaveListView.as_view(),   name='admin-leave-list'),
    path('admin/leaves/<int:pk>/action/',  AdminLeaveActionView.as_view(), name='admin-leave-action'),

    # Super Admin
    path('stats/', DoctorStatsView.as_view(), name='doctor-stats'),
]

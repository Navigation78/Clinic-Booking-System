from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.health, name="health"),
    path(
        "appointments", views.AppointmentCreateView.as_view(), name="appointment-create"
    ),
    path(
        "appointments/<uuid:pk>/cancel",
        views.AppointmentCancelView.as_view(),
        name="appointment-cancel",
    ),
    path(
        "appointments/<uuid:pk>/reschedule",
        views.AppointmentRescheduleView.as_view(),
        name="appointment-reschedule",
    ),
        path(
        "doctors/<uuid:pk>/availability",
        views.DoctorAvailabilityView.as_view(),
        name="doctor-availability",
    ),
]


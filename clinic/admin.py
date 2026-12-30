from django.contrib import admin

from .models import Appointment, Doctor, Patient, WorkingHours


class WorkingHoursInline(admin.TabularInline):
    model = WorkingHours
    extra = 0


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ("name", "specialty")
    search_fields = ("name",)
    inlines = [WorkingHoursInline]


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "email")
    search_fields = ("name", "phone")


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("doctor", "patient", "start_time", "status")
    list_filter = ("status", "doctor")
    date_hierarchy = "start_time"
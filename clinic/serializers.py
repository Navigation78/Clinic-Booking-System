from rest_framework import serializers

from .models import Appointment


class BookAppointmentSerializer(serializers.Serializer):
    doctor_id = serializers.UUIDField()
    patient_id = serializers.UUIDField()
    start_time = serializers.DateTimeField()


class CancelAppointmentSerializer(serializers.Serializer):
    # Required, and blank or whitespace-only text is rejected.
    reason = serializers.CharField(max_length=500)


class RescheduleAppointmentSerializer(serializers.Serializer):
    start_time = serializers.DateTimeField()


class AppointmentSerializer(serializers.ModelSerializer):
    doctor_id = serializers.UUIDField(read_only=True)
    patient_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = Appointment
        fields = [
            "id",
            "doctor_id",
            "patient_id",
            "start_time",
            "end_time",
            "status",
            "cancel_reason",
            "cancelled_at",
        ]

class AvailabilityQuerySerializer(serializers.Serializer):
    """Checks the ?date=YYYY-MM-DD part of the request."""

    date = serializers.DateField()


class SlotSerializer(serializers.Serializer):
    start_time = serializers.DateTimeField()
    end_time = serializers.DateTimeField()
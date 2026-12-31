from rest_framework import serializers

from .models import Appointment


class BookAppointmentSerializer(serializers.Serializer):
    """Checks the shape of the request: required fields and valid formats."""

    doctor_id = serializers.UUIDField()
    patient_id = serializers.UUIDField()
    start_time = serializers.DateTimeField()


class AppointmentSerializer(serializers.ModelSerializer):
    """How an appointment looks in responses."""

    doctor_id = serializers.UUIDField(read_only=True)
    patient_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = Appointment
        fields = ["id", "doctor_id", "patient_id", "start_time", "end_time", "status"]

from django.http import JsonResponse
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from .services.availability import doctor_availability, slot_length
from .serializers import (
    AppointmentSerializer,
    BookAppointmentSerializer,
    CancelAppointmentSerializer,
    RescheduleAppointmentSerializer,
    AvailabilityQuerySerializer,
    SlotSerializer,
)
from .services.booking import (
    book_appointment,
    cancel_appointment,
    reschedule_appointment,
)


def health(request):
    return JsonResponse({"status": "ok"})


class AppointmentCreateView(APIView):
    def post(self, request):
        serializer = BookAppointmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appointment = book_appointment(**serializer.validated_data)
        return Response(
            AppointmentSerializer(appointment).data, status=status.HTTP_201_CREATED
        )


class AppointmentCancelView(APIView):
    def patch(self, request, pk):
        serializer = CancelAppointmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appointment = cancel_appointment(
            appointment_id=pk, reason=serializer.validated_data["reason"]
        )
        return Response(AppointmentSerializer(appointment).data)


class AppointmentRescheduleView(APIView):
    def patch(self, request, pk):
        serializer = RescheduleAppointmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appointment = reschedule_appointment(
            appointment_id=pk,
            new_start_time=serializer.validated_data["start_time"],
        )
        return Response(AppointmentSerializer(appointment).data)

class DoctorAvailabilityView(APIView):
    def get(self, request, pk):
        query = AvailabilityQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        day = query.validated_data["date"]

        starts = doctor_availability(doctor_id=pk, day=day)
        slots = [{"start_time": s, "end_time": s + slot_length()} for s in starts]
        return Response(
            {
                "doctor_id": str(pk),
                "date": day.isoformat(),
                "slots": SlotSerializer(slots, many=True).data,
            }
        )
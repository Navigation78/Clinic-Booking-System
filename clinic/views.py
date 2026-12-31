from django.http import JsonResponse
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import AppointmentSerializer, BookAppointmentSerializer
from .services.booking import book_appointment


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

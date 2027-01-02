from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.views import exception_handler as drf_exception_handler


class BookingError(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "invalid_request"
    default_detail = "The request is invalid."


class SlotInPastError(BookingError):
    default_code = "slot_in_past"
    default_detail = "That time has already passed. Choose a future slot."


class SlotBoundaryError(BookingError):
    default_code = "slot_not_on_boundary"
    default_detail = "Appointments start every 30 minutes, for example at 09:00 or 09:30."


class OutsideWorkingHoursError(BookingError):
    default_code = "outside_working_hours"
    default_detail = "That time is outside the doctor's working hours for that day."


class SlotTakenError(BookingError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "slot_taken"
    default_detail = "That slot is already booked."


class ResourceNotFoundError(BookingError):
    status_code = status.HTTP_404_NOT_FOUND
    default_code = "not_found"
    default_detail = "Resource not found."


class AlreadyCancelledError(BookingError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "already_cancelled"
    default_detail = "This appointment has already been cancelled."


class AppointmentCancelledError(BookingError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "appointment_cancelled"
    default_detail = (
        "A cancelled appointment cannot be rescheduled. Book a new slot instead."
    )


class AppointmentInPastError(BookingError):
    default_code = "appointment_in_past"
    default_detail = (
        "This appointment has already started or passed and cannot be changed."
    )


class SameSlotError(BookingError):
    default_code = "same_slot"
    default_detail = "The appointment is already at that time. Choose a different slot."

class SlotTooSoonError(BookingError):
    default_code = "slot_too_soon"
    default_detail = "Appointments must be booked at least 60 minutes ahead."

def api_exception_handler(exc, context):
    """Give every error response the same shape: {"error": {"code", "message"}}."""
    response = drf_exception_handler(exc, context)
    if response is None:
        return None  # unexpected errors stay as a plain 500

    if isinstance(exc, ValidationError):
        body = {
            "code": "validation_error",
            "message": "The request data is invalid.",
            "details": response.data,
        }
    else:
        detail = (
            response.data.get("detail", "An error occurred.")
            if isinstance(response.data, dict)
            else "An error occurred."
        )
        body = {"code": getattr(detail, "code", "error"), "message": str(detail)}

    response.data = {"error": body}
    return response

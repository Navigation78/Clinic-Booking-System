from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from ..exceptions import (
    AlreadyCancelledError,
    AppointmentCancelledError,
    AppointmentInPastError,
    OutsideWorkingHoursError,
    ResourceNotFoundError,
    SameSlotError,
    SlotBoundaryError,
    SlotInPastError,
    SlotTakenError,
    SlotTooSoonError,
)
from ..models import Appointment, AppointmentStatus, Doctor, Patient
from .availability import day_slot_starts, slot_length, earliest_bookable


def _get_or_404(model, pk, label):
    try:
        return model.objects.get(pk=pk)
    except model.DoesNotExist:
        raise ResourceNotFoundError(f"{label} not found.")


def _locked_appointment(appointment_id):
    """Fetch an appointment and lock its row until the transaction ends."""
    try:
        return Appointment.objects.select_for_update().get(pk=appointment_id)
    except Appointment.DoesNotExist:
        raise ResourceNotFoundError("Appointment not found.")


def validate_slot(doctor, start_time, now):
    """The checks every booking (and reschedule) must pass, in README 1.8 order."""
    if start_time <= now:
        raise SlotInPastError()

    # Bonus rule: no bookings within the next hour.
    if start_time < earliest_bookable(now):
        raise SlotTooSoonError(
            f"Appointments must be booked at least "
            f"{settings.MIN_BOOKING_LEAD_MINUTES} minutes ahead."
        )

    local_start = timezone.localtime(start_time)
    minutes_into_day = local_start.hour * 60 + local_start.minute
    if (
        local_start.second
        or local_start.microsecond
        or minutes_into_day % settings.SLOT_MINUTES
    ):
        raise SlotBoundaryError()

    if start_time not in day_slot_starts(doctor, local_start.date()):
        raise OutsideWorkingHoursError()

def book_appointment(*, doctor_id, patient_id, start_time, now=None):
    """Book a slot, or raise an error saying exactly why not."""
    now = now or timezone.now()

    doctor = _get_or_404(Doctor, doctor_id, "Doctor")
    patient = _get_or_404(Patient, patient_id, "Patient")

    validate_slot(doctor, start_time, now)

    # Layer 1: a friendly check in code.
    if Appointment.objects.filter(
        doctor=doctor, start_time=start_time, status=AppointmentStatus.BOOKED
    ).exists():
        raise SlotTakenError()

    # Layer 2: the database constraint catches any race past the check above.
    try:
        with transaction.atomic():
            return Appointment.objects.create(
                doctor=doctor,
                patient=patient,
                start_time=start_time,
                end_time=start_time + slot_length(),
            )
    except IntegrityError:
        raise SlotTakenError()


def cancel_appointment(*, appointment_id, reason, now=None):
    """Cancel an appointment. The slot becomes bookable again automatically,
    because availability only counts appointments whose status is 'booked'."""
    now = now or timezone.now()

    with transaction.atomic():
        appointment = _locked_appointment(appointment_id)

        if appointment.status == AppointmentStatus.CANCELLED:
            raise AlreadyCancelledError()
        if appointment.start_time <= now:
            raise AppointmentInPastError()

        appointment.status = AppointmentStatus.CANCELLED
        appointment.cancel_reason = reason
        appointment.cancelled_at = now
        appointment.save(
            update_fields=["status", "cancel_reason", "cancelled_at", "updated_at"]
        )
    return appointment


def reschedule_appointment(*, appointment_id, new_start_time, now=None):
    """Move an appointment to a new slot with the same doctor.

    The old slot is freed automatically (the appointment no longer sits there),
    and the new slot is validated exactly like a fresh booking.
    """
    now = now or timezone.now()

    with transaction.atomic():
        appointment = _locked_appointment(appointment_id)

        if appointment.status == AppointmentStatus.CANCELLED:
            raise AppointmentCancelledError()
        if appointment.start_time <= now:
            raise AppointmentInPastError()
        if new_start_time == appointment.start_time:
            raise SameSlotError()

        validate_slot(appointment.doctor, new_start_time, now)

        if (
            Appointment.objects.filter(
                doctor=appointment.doctor,
                start_time=new_start_time,
                status=AppointmentStatus.BOOKED,
            )
            .exclude(pk=appointment.pk)
            .exists()
        ):
            raise SlotTakenError()

        appointment.start_time = new_start_time
        appointment.end_time = new_start_time + slot_length()
        try:
            # A nested transaction, so a database rejection doesn't break the outer one.
            with transaction.atomic():
                appointment.save(update_fields=["start_time", "end_time", "updated_at"])
        except IntegrityError:
            raise SlotTakenError()
    return appointment

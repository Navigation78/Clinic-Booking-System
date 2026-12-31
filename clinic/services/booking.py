from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from ..exceptions import (
    OutsideWorkingHoursError,
    ResourceNotFoundError,
    SlotBoundaryError,
    SlotInPastError,
    SlotTakenError,
)
from ..models import Appointment, AppointmentStatus, Doctor, Patient
from .availability import day_slot_starts, slot_length


def _get_or_404(model, pk, label):
    try:
        return model.objects.get(pk=pk)
    except model.DoesNotExist:
        raise ResourceNotFoundError(f"{label} not found.")


def validate_slot(doctor, start_time, now):
    """The checks every booking must pass, in the order from README 1.8.

    (A reschedule will reuse this later.)
    """
    if start_time <= now:
        raise SlotInPastError()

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
    """Book a slot, or raise an error saying exactly why not.

    `now` can be passed in so tests control the clock.
    """
    now = now or timezone.now()

    doctor = _get_or_404(Doctor, doctor_id, "Doctor")
    patient = _get_or_404(Patient, patient_id, "Patient")

    validate_slot(doctor, start_time, now)

    # Layer 1: a friendly check in code.
    if Appointment.objects.filter(
        doctor=doctor, start_time=start_time, status=AppointmentStatus.BOOKED
    ).exists():
        raise SlotTakenError()

    # Layer 2: the database constraint. If two requests race past the check
    # above, PostgreSQL rejects the second save, and we turn that into a 409.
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

from datetime import datetime, timedelta

from django.conf import settings
from django.utils import timezone

from ..models import WorkingHours

from ..exceptions import ResourceNotFoundError
from ..models import Appointment, AppointmentStatus, Doctor, WorkingHours


def slot_length():
    return timedelta(minutes=settings.SLOT_MINUTES)


def day_slot_starts(doctor, day):
    """Every slot start time for this doctor on this date (a date in clinic time).

    Returns timezone-aware datetimes. An empty list means the doctor does not
    work that day.
    """
    tz = timezone.get_current_timezone()  # Africa/Nairobi, from settings
    try:
        hours = WorkingHours.objects.get(doctor=doctor, weekday=day.weekday())
    except WorkingHours.DoesNotExist:
        return []

    window_start = datetime.combine(day, hours.start_time, tzinfo=tz)
    window_end = datetime.combine(day, hours.end_time, tzinfo=tz)
    step = slot_length()

    starts = []
    current = window_start
    while current + step <= window_end:  # the whole slot must fit inside the window
        starts.append(current)
        current += step
    return starts


def available_slots(doctor, day, now):
    """Free slot start times for a doctor on a date.

    A slot is free if it has not started yet and no booked appointment sits on it.
    """
    starts = day_slot_starts(doctor, day)
    if not starts:
        return []  # the doctor does not work that day

    booked = set(
        Appointment.objects.filter(
            doctor=doctor,
            status=AppointmentStatus.BOOKED,
            start_time__gte=starts[0],
            start_time__lt=starts[-1] + slot_length(),
        ).values_list("start_time", flat=True)
    )
    return [start for start in starts if start >= earliest_bookable(now) and start not in booked]

def doctor_availability(*, doctor_id, day, now=None):
    """Look up the doctor (404 if unknown) and return their free slot starts."""
    now = now or timezone.now()
    try:
        doctor = Doctor.objects.get(pk=doctor_id)
    except Doctor.DoesNotExist:
        raise ResourceNotFoundError("Doctor not found.")
    return available_slots(doctor, day, now)

def earliest_bookable(now):
    """The earliest start time a patient may book (bonus rule: 1 hour ahead)."""
    return now + timedelta(minutes=settings.MIN_BOOKING_LEAD_MINUTES)
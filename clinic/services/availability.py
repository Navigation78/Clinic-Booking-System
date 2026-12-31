from datetime import datetime, timedelta

from django.conf import settings
from django.utils import timezone

from ..models import WorkingHours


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

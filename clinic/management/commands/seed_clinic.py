from datetime import time

from django.core.management.base import BaseCommand

from clinic.models import Doctor, Patient, WorkingHours

MON_FRI = range(0, 5)

# (name, specialty, working weekdays, start, end)  weekday: 0 = Monday ... 6 = Sunday
DOCTORS = [
    ("Dr. Achieng Otieno", "General Practice", MON_FRI, time(9, 0), time(17, 0)),
    ("Dr. Kamau Mwangi", "General Practice", MON_FRI, time(8, 0), time(16, 0)),
    ("Dr. Fatuma Hassan", "Paediatrics", MON_FRI, time(9, 0), time(13, 0)),
    ("Dr. Wanjiru Njoroge", "Gynaecology", range(1, 6), time(10, 0), time(18, 0)),  # Tue-Sat
    ("Dr. Brian Kiptoo", "Internal Medicine", range(0, 4), time(9, 0), time(17, 0)),  # Mon-Thu
]

# Made-up patients and numbers. Never put real people's details in this file.
# Made-up patients and numbers. Never put real people's details in this file.
PATIENTS = [
    ("Amina Yusuf", "+254700000001"),
    ("Peter Odhiambo", "0700000002"),
    ("Grace Wambui", "+254700000003"),
    ("Samuel Kiprop", "0700000004"),
    ("Esther Naliaka", "+254100000005"),
]

class Command(BaseCommand):
    help = "Create the demo doctors, working hours and patients (safe to run repeatedly)."

    def handle(self, *args, **options):
        for name, specialty, weekdays, start, end in DOCTORS:
            doctor, _ = Doctor.objects.get_or_create(
                name=name, defaults={"specialty": specialty}
            )
            for weekday in weekdays:
                WorkingHours.objects.update_or_create(
                    doctor=doctor,
                    weekday=weekday,
                    defaults={"start_time": start, "end_time": end},
                )

        for name, phone in PATIENTS:
            Patient.objects.get_or_create(name=name, defaults={"phone": phone})

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed data ready: {Doctor.objects.count()} doctors, "
                f"{WorkingHours.objects.count()} working-hours rows, "
                f"{Patient.objects.count()} patients."
            )
        )
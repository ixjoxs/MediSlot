"""
Logic Tier - Models & Custom Exception
------------------------------------
This file defines:
1. ValidationError: our custom exception raised when any business rule fails.
2. OOP classes (Doctor, Patient, Appointment, VisitNote, WaitlistEntry).
"""

from datetime import datetime


class ValidationError(Exception):
    """Custom exception raised when input validation or a clinic rule fails."""
    pass


class Doctor:
    """Represents one doctor and their daily shift hours (HH:MM)."""

    def __init__(self, id, name, specialty, shift_start, shift_end):
        self.id = id
        self.name = name.strip()
        self.specialty = specialty.strip()
        self.shift_start = shift_start.strip()
        self.shift_end = shift_end.strip()

        # Basic validation: name and specialty must not be empty
        if self.name == "":
            raise ValidationError("Doctor name is required")
        if self.specialty == "":
            raise ValidationError("Doctor specialty is required")

        # Validate shift times are HH:MM and end time is after start time
        try:
            start_time = datetime.strptime(self.shift_start, "%H:%M")
            end_time = datetime.strptime(self.shift_end, "%H:%M")
        except ValueError:
            raise ValidationError("Shift time must be in HH:MM format")

        if start_time >= end_time:
            raise ValidationError("Shift end must be after shift start")

    def label(self):
        """Readable text shown in dropdown menus, e.g. 'Dr. Hana (Cardiology)'."""
        return self.name + " (" + self.specialty + ")"


class Patient:
    """Represents a registered clinic patient."""

    def __init__(self, id, name, phone, birth_year):
        self.id = id
        self.name = name.strip()
        self.phone = phone.strip()
        self.birth_year = int(birth_year)

        if self.name == "":
            raise ValidationError("Patient name is required")

        # Rule R7 (format check): phone must be exactly 11 digits
        if len(self.phone) != 11 or not self.phone.isdigit():
            raise ValidationError("Phone number must be 11 digits")

        # Birth year must be realistic
        current_year = datetime.now().year
        if self.birth_year < 1900 or self.birth_year > current_year:
            raise ValidationError(f"Birth year must be between 1900 and {current_year}")


class Appointment:
    """Represents a 30-minute visit between a doctor and a patient."""

    def __init__(self, id, doctor_id, patient_id, slot_time, status="booked", doctor_name="", patient_name=""):
        self.id = id
        self.doctor_id = doctor_id
        self.patient_id = patient_id
        self.slot_time = slot_time.strip()
        self.status = status.strip().lower()
        self.doctor_name = doctor_name
        self.patient_name = patient_name

        # Check date and time format (YYYY-MM-DD HH:MM)
        try:
            datetime.strptime(self.slot_time, "%Y-%m-%d %H:%M")
        except ValueError:
            raise ValidationError("Slot time must be in YYYY-MM-DD HH:MM format")

        # Status can only be one of the 3 allowed states
        if self.status not in ("booked", "done", "cancelled"):
            raise ValidationError("Status must be booked, done, or cancelled")


class VisitNote:
    """Represents a doctor's diagnosis note after a visit."""

    def __init__(self, id, patient_id, date, diagnosis, doctor_id=None, appointment_id=None, doctor_name="Clinic Staff"):
        self.id = id
        self.patient_id = patient_id
        self.doctor_id = doctor_id
        self.appointment_id = appointment_id
        self.date = date.strip()
        self.diagnosis = diagnosis.strip()
        self.doctor_name = doctor_name

        if self.diagnosis == "":
            raise ValidationError("Diagnosis cannot be empty")


class WaitlistEntry:
    """Bonus: Represents a patient waiting for a booked slot to become free."""

    def __init__(self, id, doctor_id, patient_id, slot_time, created_at, status="waiting", doctor_name="", patient_name=""):
        self.id = id
        self.doctor_id = doctor_id
        self.patient_id = patient_id
        self.slot_time = slot_time
        self.created_at = created_at
        self.status = status
        self.doctor_name = doctor_name
        self.patient_name = patient_name

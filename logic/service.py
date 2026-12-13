"""
Logic Tier - AppointmentService (Business Rules R1 to R8)
---------------------------------------------------------
This class sits between the UI (Gradio) and the Database (SQLite).
It checks every business rule BEFORE saving anything to the database.
If a rule is broken, it raises ValidationError with a clear message.
"""

import csv
import os
from datetime import datetime, timedelta

from logic.models import ValidationError

SLOT_MINUTES = 30
MAX_VISITS_PER_DAY = 16
MIN_CANCEL_HOURS = 2
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sort_key_time(row):
    """Helper used to sort schedule table rows by their Time column."""
    return row["Time"]


class AppointmentService:
    """Contains all clinic rules, scheduling logic, waitlist fill, and CSV export."""

    def __init__(self, db):
        self.db = db

    # ==========================================================
    # DOCTORS & PATIENTS (Pass-through to Data Tier)
    # ==========================================================

    def add_doctor(self, name, specialty, shift_start, shift_end):
        return self.db.add_doctor(name, specialty, shift_start, shift_end)

    def update_doctor(self, doctor_id, name, specialty, shift_start, shift_end):
        return self.db.update_doctor(doctor_id, name, specialty, shift_start, shift_end)

    def delete_doctor(self, doctor_id):
        return self.db.delete_doctor(doctor_id)

    def list_doctors(self):
        return self.db.list_doctors()

    def register_patient(self, name, phone, birth_year):
        return self.db.add_patient(name, phone, birth_year)

    def update_patient(self, patient_id, name, phone, birth_year):
        return self.db.update_patient(patient_id, name, phone, birth_year)

    def delete_patient(self, patient_id):
        return self.db.delete_patient(patient_id)

    def find_patients(self, query=""):
        return self.db.find_patient(query)

    # ==========================================================
    # BOOKING & CANCELLING (Rules R1 to R6)
    # ==========================================================

    def book(self, doctor_id, patient_id, slot_time):
        """Book a 30-minute appointment after checking rules R1, R2, R4, R5, R6."""
        # 1. Make sure doctor and patient exist in database
        doctor = self.db.get_doctor(doctor_id)
        if doctor is None:
            raise ValidationError("Selected doctor does not exist")

        patient = self.db.get_patient(patient_id)
        if patient is None:
            raise ValidationError("Selected patient does not exist")

        # 2. Parse slot string into datetime object
        slot_dt = self.parse_slot(slot_time)
        clean_slot = slot_dt.strftime("%Y-%m-%d %H:%M")
        date_only = slot_dt.strftime("%Y-%m-%d")

        # Rule R5: Appointments last 30 minutes and start on :00 or :30
        if slot_dt.minute != 0 and slot_dt.minute != 30:
            raise ValidationError("Pick a 30-minute slot")

        # Rule R2: Slot must fall inside the doctor's shift hours
        if not self.is_within_shift(doctor, slot_dt):
            raise ValidationError(
                f"Slot {slot_dt.strftime('%H:%M')} is outside {doctor.name}'s shift "
                f"({doctor.shift_start} - {doctor.shift_end})"
            )

        # Rule R1: Same doctor + same slot cannot be booked twice
        if self.db.is_slot_taken(doctor_id, clean_slot):
            raise ValidationError("Slot is already booked for this doctor")

        # Rule R6: A doctor has at most 16 appointments per day
        day_total = self.db.count_doctor_day_appointments(doctor_id, date_only)
        if day_total >= MAX_VISITS_PER_DAY:
            raise ValidationError("Doctor is fully booked")

        # Rule R4: A patient cannot hold two appointments on the same day
        if self.db.has_patient_appointment_on_day(patient_id, date_only):
            raise ValidationError("You already have a visit that day")

        # All rules passed -> save appointment in SQLite
        return self.db.add_appointment(doctor_id, patient_id, clean_slot, "booked")

    def cancel(self, appointment_id, now=None):
        """Cancel an appointment (Rule R3) and auto-fill from waiting list if possible."""
        appt = self.db.get_appointment(appointment_id)
        if appt is None:
            raise ValidationError("Appointment not found")
        if appt.status == "cancelled":
            raise ValidationError("Appointment is already cancelled")
        if appt.status == "done":
            raise ValidationError("Completed appointments cannot be cancelled")

        # Use current time unless a test passes a custom 'now' time
        if now is not None:
            current_time = now
        else:
            current_time = datetime.now()

        slot_dt = self.parse_slot(appt.slot_time)

        # Rule R3: Cancel is allowed only 2+ hours before the slot
        time_left = slot_dt - current_time
        if time_left < timedelta(hours=MIN_CANCEL_HOURS):
            raise ValidationError("Cancel only allowed 2+ hours before the slot")

        cancelled = self.db.update_appointment_status(appointment_id, "cancelled")

        # Bonus feature: automatically give this freed slot to the waiting list
        auto_filled = self.fill_from_waitlist(appt.doctor_id, appt.slot_time)
        return cancelled, auto_filled

    # ==========================================================
    # BONUS: WAITING LIST LOGIC
    # ==========================================================

    def join_waitlist(self, doctor_id, patient_id, slot_time):
        """Add a patient to the waiting list for an already-booked slot."""
        doctor = self.db.get_doctor(doctor_id)
        if doctor is None:
            raise ValidationError("Selected doctor does not exist")

        patient = self.db.get_patient(patient_id)
        if patient is None:
            raise ValidationError("Selected patient does not exist")

        slot_dt = self.parse_slot(slot_time)
        if slot_dt.minute != 0 and slot_dt.minute != 30:
            raise ValidationError("Pick a 30-minute slot")
        if not self.is_within_shift(doctor, slot_dt):
            raise ValidationError("Slot is outside the doctor's shift hours")

        clean_slot = slot_dt.strftime("%Y-%m-%d %H:%M")
        if not self.db.is_slot_taken(doctor_id, clean_slot):
            raise ValidationError("This slot is free; please book it directly")

        return self.db.add_to_waitlist(doctor_id, patient_id, clean_slot)

    def fill_from_waitlist(self, doctor_id, slot_time):
        """Book the first eligible patient waiting for a newly cancelled slot."""
        date_only = slot_time[:10]

        while True:
            waiting = self.db.next_waitlist_entry(doctor_id, slot_time)
            if waiting is None:
                return None

            # Skip if that waiting patient already booked another visit on the same day (Rule R4)
            if self.db.has_patient_appointment_on_day(waiting.patient_id, date_only):
                self.db.mark_waitlist_status(waiting.id, "cancelled")
                continue

            # Check doctor's daily limit (Rule R6)
            if self.db.count_doctor_day_appointments(doctor_id, date_only) >= MAX_VISITS_PER_DAY:
                return None

            # Auto-book the slot and mark waitlist entry as fulfilled
            new_appt = self.db.add_appointment(doctor_id, waiting.patient_id, slot_time, "booked")
            self.db.mark_waitlist_status(waiting.id, "fulfilled")
            return new_appt

    # ==========================================================
    # VISIT NOTES (Rule R8)
    # ==========================================================

    def add_visit_note(self, patient_id, diagnosis, visit_time=None, doctor_id=None, appointment_id=None, now=None):
        """Record a diagnosis note after the visit has occurred (Rule R8)."""
        patient = self.db.get_patient(patient_id)
        if patient is None:
            raise ValidationError("Selected patient does not exist")

        if now is not None:
            current_time = now
        else:
            current_time = datetime.now()

        appt = None
        if appointment_id is not None:
            appt = self.db.get_appointment(appointment_id)
            if appt is None:
                raise ValidationError("Appointment not found")
            if appt.patient_id != patient_id:
                raise ValidationError("Appointment belongs to another patient")
            if appt.status == "cancelled":
                raise ValidationError("Cannot add a note to a cancelled appointment")

            visit_dt = self.parse_slot(appt.slot_time)
            date_text = appt.slot_time
            doctor_id = appt.doctor_id
        else:
            if visit_time:
                raw_time = visit_time.strip()
            else:
                raw_time = current_time.strftime("%Y-%m-%d %H:%M")
            visit_dt = self.parse_any_datetime(raw_time)
            date_text = visit_dt.strftime("%Y-%m-%d %H:%M")

        # Rule R8: Visit notes can only be added AFTER the visit time
        if visit_dt > current_time:
            raise ValidationError("Visit has not happened yet")

        note = self.db.add_visit_note(patient_id, date_text, diagnosis, doctor_id, appointment_id)

        # If linked to a booked appointment, mark that appointment as 'done'
        if appt is not None and appt.status == "booked":
            self.db.update_appointment_status(appt.id, "done")

        return note

    def get_patient_history(self, patient_id):
        return self.db.history(patient_id)

    # ==========================================================
    # DAY SCHEDULE TABLE & CSV EXPORT
    # ==========================================================

    def get_doctor_day_slots(self, doctor_id, date_str):
        """Build the full 30-min shift timeline and KPI counts for a doctor on one date."""
        doctor = self.db.get_doctor(doctor_id)
        if doctor is None:
            raise ValidationError("Doctor not found")

        self.parse_date(date_str)
        appointments = self.db.appointments_by_day(doctor_id, date_str)

        # Separate active appointments (booked/done) from cancelled ones
        active_map = {}
        cancelled_list = []
        today_count = 0

        for appt in appointments:
            hhmm = appt.slot_time[11:16]  # Extract 'HH:MM' from 'YYYY-MM-DD HH:MM'
            if appt.status == "cancelled":
                cancelled_list.append(appt)
            else:
                active_map[hhmm] = appt
                today_count += 1

        timeline = []
        free_count = 0

        # Walk through every 30-minute slot in the doctor's shift
        shift_slots = self.generate_shift_slots(doctor)
        for hhmm in shift_slots:
            if hhmm in active_map:
                appt = active_map[hhmm]
                if appt.status == "done":
                    status_label = "Done"
                else:
                    status_label = "Booked"
                timeline.append({
                    "Appointment ID": appt.id,
                    "Time": hhmm,
                    "Patient": appt.patient_name,
                    "Status": status_label,
                })
            else:
                free_count += 1
                timeline.append({
                    "Appointment ID": None,
                    "Time": hhmm,
                    "Patient": "(free)",
                    "Status": "Open",
                })

        # Also show cancelled visits in the table
        for appt in cancelled_list:
            timeline.append({
                "Appointment ID": appt.id,
                "Time": appt.slot_time[11:16],
                "Patient": appt.patient_name,
                "Status": "Cancelled",
            })

        timeline.sort(key=sort_key_time)

        stats = {
            "today": today_count,
            "free": free_count,
            "cancelled": len(cancelled_list),
        }
        return timeline, stats

    def export_daily_schedule_csv(self, date_str, doctor_id=None, output_path=None):
        """Requirement: Export one daily schedule report to CSV."""
        self.parse_date(date_str)
        rows = self.db.search_appointments(date_str=date_str, doctor_id=doctor_id)

        if output_path is None:
            exports_dir = os.path.join(PROJECT_ROOT, "exports")
            os.makedirs(exports_dir, exist_ok=True)
            if doctor_id:
                tag = "doc" + str(doctor_id)
            else:
                tag = "all"
            file_path = os.path.join(exports_dir, f"schedule_{date_str}_{tag}.csv")
        else:
            file_path = str(output_path)
            os.makedirs(os.path.dirname(file_path), exist_ok=True)

        with open(file_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Appointment ID", "Doctor", "Patient", "Slot Time", "Status"])
            for appt in rows:
                writer.writerow([appt.id, appt.doctor_name, appt.patient_name, appt.slot_time, appt.status])

        return file_path

    # ==========================================================
    # SIMPLE DATE & TIME HELPERS
    # ==========================================================

    def generate_shift_slots(self, doctor):
        """Return a list like ['09:00', '09:30', ...] inside the doctor's shift."""
        start_dt = datetime.strptime(doctor.shift_start, "%H:%M")
        end_dt = datetime.strptime(doctor.shift_end, "%H:%M")
        slots = []
        current = start_dt
        while current + timedelta(minutes=SLOT_MINUTES) <= end_dt:
            slots.append(current.strftime("%H:%M"))
            current = current + timedelta(minutes=SLOT_MINUTES)
        return slots

    def is_within_shift(self, doctor, slot_dt):
        """Check that a 30-min slot starts >= shift_start and ends <= shift_end."""
        slot_only = datetime.strptime(slot_dt.strftime("%H:%M"), "%H:%M")
        shift_start = datetime.strptime(doctor.shift_start, "%H:%M")
        shift_end = datetime.strptime(doctor.shift_end, "%H:%M")
        slot_end = slot_only + timedelta(minutes=SLOT_MINUTES)
        return slot_only >= shift_start and slot_end <= shift_end

    def parse_slot(self, slot_time):
        try:
            return datetime.strptime(slot_time.strip(), "%Y-%m-%d %H:%M")
        except ValueError:
            raise ValidationError("Invalid date/time format. Use YYYY-MM-DD HH:MM")

    def parse_date(self, date_str):
        try:
            return datetime.strptime(date_str.strip(), "%Y-%m-%d")
        except ValueError:
            raise ValidationError("Invalid date format. Use YYYY-MM-DD")

    def parse_any_datetime(self, text):
        clean_text = text.strip()
        try:
            return datetime.strptime(clean_text, "%Y-%m-%d %H:%M")
        except ValueError:
            pass
        try:
            return datetime.strptime(clean_text, "%Y-%m-%d")
        except ValueError:
            raise ValidationError("Invalid date format. Use YYYY-MM-DD or YYYY-MM-DD HH:MM")

"""
Data Tier - SQLite Database Class
---------------------------------
All SQL queries live here. The UI and Logic tiers never write raw SQL directly.
We use '?' placeholders in all queries to prevent SQL injection.
"""

import os
import sqlite3
from datetime import datetime

from logic.models import Appointment, Doctor, Patient, ValidationError, VisitNote, WaitlistEntry

# Locate schema.sql and medislot.db inside the data/ folder
DATA_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(DATA_DIR, "medislot.db")
SCHEMA_PATH = os.path.join(DATA_DIR, "schema.sql")


class Database:
    """Handles SQLite connection, table creation, and CRUD operations."""

    def __init__(self, db_path=DEFAULT_DB_PATH):
        self.db_path = str(db_path)
        self.init_schema()

    def connect(self):
        """Open a SQLite connection with Foreign Keys turned ON."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Lets us read columns by name like row["name"]
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def init_schema(self):
        """Run schema.sql to create tables if they do not exist yet."""
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            sql = f.read()
        conn = self.connect()
        try:
            conn.executescript(sql)
            conn.commit()
        finally:
            conn.close()

    # ==========================================================
    # DOCTORS CRUD (Create, Read, Update, Delete)
    # ==========================================================

    def add_doctor(self, name, specialty, shift_start, shift_end):
        doc = Doctor(None, name, specialty, shift_start, shift_end)
        conn = self.connect()
        try:
            cur = conn.execute(
                "INSERT INTO doctors (name, specialty, shift_start, shift_end) VALUES (?, ?, ?, ?)",
                (doc.name, doc.specialty, doc.shift_start, doc.shift_end),
            )
            conn.commit()
            doc.id = cur.lastrowid
        finally:
            conn.close()
        return doc

    def get_doctor(self, doctor_id):
        conn = self.connect()
        try:
            row = conn.execute(
                "SELECT id, name, specialty, shift_start, shift_end FROM doctors WHERE id = ?",
                (doctor_id,),
            ).fetchone()
        finally:
            conn.close()

        if row is None:
            return None
        return Doctor(row["id"], row["name"], row["specialty"], row["shift_start"], row["shift_end"])

    def list_doctors(self):
        conn = self.connect()
        try:
            rows = conn.execute(
                "SELECT id, name, specialty, shift_start, shift_end FROM doctors ORDER BY id"
            ).fetchall()
        finally:
            conn.close()

        doctors = []
        for r in rows:
            doctors.append(Doctor(r["id"], r["name"], r["specialty"], r["shift_start"], r["shift_end"]))
        return doctors

    def update_doctor(self, doctor_id, name, specialty, shift_start, shift_end):
        doc = Doctor(doctor_id, name, specialty, shift_start, shift_end)
        conn = self.connect()
        try:
            cur = conn.execute(
                "UPDATE doctors SET name = ?, specialty = ?, shift_start = ?, shift_end = ? WHERE id = ?",
                (doc.name, doc.specialty, doc.shift_start, doc.shift_end, doctor_id),
            )
            conn.commit()
            if cur.rowcount == 0:
                raise ValidationError("Doctor not found")
        finally:
            conn.close()
        return doc

    def delete_doctor(self, doctor_id):
        conn = self.connect()
        try:
            cur = conn.execute("DELETE FROM doctors WHERE id = ?", (doctor_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()

    # ==========================================================
    # PATIENTS CRUD & SEARCH (Enforces Rule R7 in Data Tier)
    # ==========================================================

    def add_patient(self, name, phone, birth_year):
        # Patient.__init__ checks that phone has 11 digits
        pat = Patient(None, name, phone, birth_year)
        conn = self.connect()
        try:
            cur = conn.execute(
                "INSERT INTO patients (name, phone, birth_year) VALUES (?, ?, ?)",
                (pat.name, pat.phone, pat.birth_year),
            )
            conn.commit()
            pat.id = cur.lastrowid
        except sqlite3.IntegrityError:
            # SQLite UNIQUE(phone) rejects duplicate phone numbers (Rule R7)
            raise ValidationError("Phone already registered")
        finally:
            conn.close()
        return pat

    def get_patient(self, patient_id):
        conn = self.connect()
        try:
            row = conn.execute(
                "SELECT id, name, phone, birth_year FROM patients WHERE id = ?",
                (patient_id,),
            ).fetchone()
        finally:
            conn.close()

        if row is None:
            return None
        return Patient(row["id"], row["name"], row["phone"], row["birth_year"])

    def find_patient(self, query=""):
        """Search patients by partial name or phone using SQL LIKE."""
        text = "%" + query.strip() + "%"
        conn = self.connect()
        try:
            rows = conn.execute(
                "SELECT id, name, phone, birth_year FROM patients WHERE name LIKE ? OR phone LIKE ? ORDER BY name",
                (text, text),
            ).fetchall()
        finally:
            conn.close()

        patients = []
        for r in rows:
            patients.append(Patient(r["id"], r["name"], r["phone"], r["birth_year"]))
        return patients

    def list_patients(self):
        return self.find_patient("")

    def update_patient(self, patient_id, name, phone, birth_year):
        pat = Patient(patient_id, name, phone, birth_year)
        conn = self.connect()
        try:
            cur = conn.execute(
                "UPDATE patients SET name = ?, phone = ?, birth_year = ? WHERE id = ?",
                (pat.name, pat.phone, pat.birth_year, patient_id),
            )
            conn.commit()
            if cur.rowcount == 0:
                raise ValidationError("Patient not found")
        except sqlite3.IntegrityError:
            raise ValidationError("Phone already registered")
        finally:
            conn.close()
        return pat

    def delete_patient(self, patient_id):
        conn = self.connect()
        try:
            cur = conn.execute("DELETE FROM patients WHERE id = ?", (patient_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()

    # ==========================================================
    # APPOINTMENTS CRUD & SCHEDULING QUERIES
    # ==========================================================

    def add_appointment(self, doctor_id, patient_id, slot_time, status="booked"):
        appt = Appointment(None, doctor_id, patient_id, slot_time, status)
        conn = self.connect()
        try:
            cur = conn.execute(
                "INSERT INTO appointments (doctor_id, patient_id, slot_time, status) VALUES (?, ?, ?, ?)",
                (appt.doctor_id, appt.patient_id, appt.slot_time, appt.status),
            )
            conn.commit()
            new_id = cur.lastrowid
        except sqlite3.IntegrityError:
            raise ValidationError("Slot is already booked or invalid doctor/patient")
        finally:
            conn.close()
        return self.get_appointment(new_id)

    def get_appointment(self, appointment_id):
        conn = self.connect()
        try:
            row = conn.execute(
                """
                SELECT a.id, a.doctor_id, a.patient_id, a.slot_time, a.status,
                       d.name AS doctor_name, p.name AS patient_name
                FROM appointments a
                JOIN doctors d ON d.id = a.doctor_id
                JOIN patients p ON p.id = a.patient_id
                WHERE a.id = ?
                """,
                (appointment_id,),
            ).fetchone()
        finally:
            conn.close()

        if row is None:
            return None
        return Appointment(
            row["id"], row["doctor_id"], row["patient_id"],
            row["slot_time"], row["status"], row["doctor_name"], row["patient_name"]
        )

    def appointments_by_day(self, doctor_id, date_str):
        """Return all appointments (booked, done, cancelled) for one doctor on one date."""
        conn = self.connect()
        try:
            rows = conn.execute(
                """
                SELECT a.id, a.doctor_id, a.patient_id, a.slot_time, a.status,
                       d.name AS doctor_name, p.name AS patient_name
                FROM appointments a
                JOIN doctors d ON d.id = a.doctor_id
                JOIN patients p ON p.id = a.patient_id
                WHERE a.doctor_id = ? AND a.slot_time LIKE ?
                ORDER BY a.slot_time ASC, a.id ASC
                """,
                (doctor_id, date_str.strip() + "%"),
            ).fetchall()
        finally:
            conn.close()

        result = []
        for r in rows:
            result.append(
                Appointment(
                    r["id"], r["doctor_id"], r["patient_id"],
                    r["slot_time"], r["status"], r["doctor_name"], r["patient_name"]
                )
            )
        return result

    def search_appointments(self, date_str=None, doctor_id=None):
        """Used for CSV export: filter appointments by date and optionally doctor."""
        sql = """
            SELECT a.id, a.doctor_id, a.patient_id, a.slot_time, a.status,
                   d.name AS doctor_name, p.name AS patient_name
            FROM appointments a
            JOIN doctors d ON d.id = a.doctor_id
            JOIN patients p ON p.id = a.patient_id
            WHERE 1=1
        """
        params = []
        if date_str:
            sql += " AND a.slot_time LIKE ?"
            params.append(date_str.strip() + "%")
        if doctor_id is not None:
            sql += " AND a.doctor_id = ?"
            params.append(doctor_id)
        sql += " ORDER BY a.slot_time ASC, a.id ASC"

        conn = self.connect()
        try:
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()

        result = []
        for r in rows:
            result.append(
                Appointment(
                    r["id"], r["doctor_id"], r["patient_id"],
                    r["slot_time"], r["status"], r["doctor_name"], r["patient_name"]
                )
            )
        return result

    def is_slot_taken(self, doctor_id, slot_time):
        """Helper for Rule R1: check if doctor already has an active visit at this slot."""
        conn = self.connect()
        try:
            row = conn.execute(
                "SELECT id FROM appointments WHERE doctor_id = ? AND slot_time = ? AND status != 'cancelled'",
                (doctor_id, slot_time),
            ).fetchone()
        finally:
            conn.close()
        return row is not None

    def count_doctor_day_appointments(self, doctor_id, date_str):
        """Helper for Rule R6: count active visits for one doctor on one day."""
        conn = self.connect()
        try:
            row = conn.execute(
                "SELECT COUNT(*) AS total FROM appointments WHERE doctor_id = ? AND slot_time LIKE ? AND status != 'cancelled'",
                (doctor_id, date_str + "%"),
            ).fetchone()
        finally:
            conn.close()
        return row["total"]

    def has_patient_appointment_on_day(self, patient_id, date_str):
        """Helper for Rule R4: check if patient already has an active visit on that day."""
        conn = self.connect()
        try:
            row = conn.execute(
                "SELECT id FROM appointments WHERE patient_id = ? AND slot_time LIKE ? AND status != 'cancelled'",
                (patient_id, date_str + "%"),
            ).fetchone()
        finally:
            conn.close()
        return row is not None

    def update_appointment_status(self, appointment_id, new_status):
        conn = self.connect()
        try:
            cur = conn.execute(
                "UPDATE appointments SET status = ? WHERE id = ?",
                (new_status, appointment_id),
            )
            conn.commit()
            if cur.rowcount == 0:
                raise ValidationError("Appointment not found")
        except sqlite3.IntegrityError:
            raise ValidationError("Slot is already booked by another patient")
        finally:
            conn.close()
        return self.get_appointment(appointment_id)

    # ==========================================================
    # VISIT NOTES & PATIENT HISTORY
    # ==========================================================

    def add_visit_note(self, patient_id, date_str, diagnosis, doctor_id=None, appointment_id=None):
        note = VisitNote(None, patient_id, date_str, diagnosis, doctor_id, appointment_id)
        conn = self.connect()
        try:
            cur = conn.execute(
                "INSERT INTO visit_notes (patient_id, doctor_id, appointment_id, date, diagnosis) VALUES (?, ?, ?, ?, ?)",
                (note.patient_id, note.doctor_id, note.appointment_id, note.date, note.diagnosis),
            )
            conn.commit()
            note.id = cur.lastrowid
        finally:
            conn.close()
        return note

    def history(self, patient_id):
        """Return all visit notes for a patient (newest first) with doctor name."""
        conn = self.connect()
        try:
            rows = conn.execute(
                """
                SELECT v.id, v.patient_id, v.doctor_id, v.appointment_id, v.date, v.diagnosis,
                       d.name AS doctor_name
                FROM visit_notes v
                LEFT JOIN doctors d ON d.id = v.doctor_id
                WHERE v.patient_id = ?
                ORDER BY v.date DESC, v.id DESC
                """,
                (patient_id,),
            ).fetchall()
        finally:
            conn.close()

        notes = []
        for r in rows:
            if r["doctor_name"]:
                doc_name = r["doctor_name"]
            else:
                doc_name = "Clinic Staff"
            notes.append(
                VisitNote(r["id"], r["patient_id"], r["date"], r["diagnosis"], r["doctor_id"], r["appointment_id"], doc_name)
            )
        return notes

    # ==========================================================
    # BONUS: WAITING LIST CRUD
    # ==========================================================

    def add_to_waitlist(self, doctor_id, patient_id, slot_time):
        now_text = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = self.connect()
        try:
            cur = conn.execute(
                "INSERT INTO waiting_list (doctor_id, patient_id, slot_time, created_at, status) VALUES (?, ?, ?, ?, 'waiting')",
                (doctor_id, patient_id, slot_time, now_text),
            )
            conn.commit()
            new_id = cur.lastrowid
        except sqlite3.IntegrityError:
            raise ValidationError("Patient is already on the waiting list for this slot")
        finally:
            conn.close()
        return self.get_waitlist_entry(new_id)

    def get_waitlist_entry(self, entry_id):
        conn = self.connect()
        try:
            row = conn.execute(
                """
                SELECT w.id, w.doctor_id, w.patient_id, w.slot_time, w.created_at, w.status,
                       d.name AS doctor_name, p.name AS patient_name
                FROM waiting_list w
                JOIN doctors d ON d.id = w.doctor_id
                JOIN patients p ON p.id = w.patient_id
                WHERE w.id = ?
                """,
                (entry_id,),
            ).fetchone()
        finally:
            conn.close()

        if row is None:
            return None
        return WaitlistEntry(
            row["id"], row["doctor_id"], row["patient_id"], row["slot_time"],
            row["created_at"], row["status"], row["doctor_name"], row["patient_name"]
        )

    def list_waitlist(self):
        conn = self.connect()
        try:
            rows = conn.execute(
                """
                SELECT w.id, w.doctor_id, w.patient_id, w.slot_time, w.created_at, w.status,
                       d.name AS doctor_name, p.name AS patient_name
                FROM waiting_list w
                JOIN doctors d ON d.id = w.doctor_id
                JOIN patients p ON p.id = w.patient_id
                ORDER BY w.id DESC
                """
            ).fetchall()
        finally:
            conn.close()

        items = []
        for r in rows:
            items.append(
                WaitlistEntry(
                    r["id"], r["doctor_id"], r["patient_id"], r["slot_time"],
                    r["created_at"], r["status"], r["doctor_name"], r["patient_name"]
                )
            )
        return items

    def next_waitlist_entry(self, doctor_id, slot_time):
        """Get the earliest (FIFO) waiting patient for a specific doctor and slot."""
        conn = self.connect()
        try:
            row = conn.execute(
                """
                SELECT w.id, w.doctor_id, w.patient_id, w.slot_time, w.created_at, w.status,
                       d.name AS doctor_name, p.name AS patient_name
                FROM waiting_list w
                JOIN doctors d ON d.id = w.doctor_id
                JOIN patients p ON p.id = w.patient_id
                WHERE w.doctor_id = ? AND w.slot_time = ? AND w.status = 'waiting'
                ORDER BY w.id ASC
                LIMIT 1
                """,
                (doctor_id, slot_time),
            ).fetchone()
        finally:
            conn.close()

        if row is None:
            return None
        return WaitlistEntry(
            row["id"], row["doctor_id"], row["patient_id"], row["slot_time"],
            row["created_at"], row["status"], row["doctor_name"], row["patient_name"]
        )

    def mark_waitlist_status(self, entry_id, status):
        conn = self.connect()
        try:
            conn.execute("UPDATE waiting_list SET status = ? WHERE id = ?", (status, entry_id))
            conn.commit()
        finally:
            conn.close()

    def remove_from_waitlist(self, entry_id):
        conn = self.connect()
        try:
            cur = conn.execute("DELETE FROM waiting_list WHERE id = ?", (entry_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()

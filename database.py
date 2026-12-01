"""
MediSlot - Clinic Appointment Scheduler
Database layer (SQLite)

Student: Abdelrahman Mohamed Ali

This file is the only file that talks directly to the SQLite database.
Other team members should import these functions instead of writing SQL.

Return rules used in this file:
    add_*                 -> new integer id
    find_*                -> one dictionary or None
    get_*, search_*       -> list of dictionaries
    update_*, delete_*    -> True when successful, False when no row matches

Error rules:
    ValueError            -> invalid input (phone, status, date format, empty text)
    sqlite3.IntegrityError -> duplicate phone, duplicate active appointment,
                              missing doctor/patient, or another database rule
    sqlite3.Error         -> unexpected database problem

All values are passed with "?" placeholders, never by joining text into SQL.
"""

import os
import sqlite3
from datetime import datetime


# Path of the folder that contains this file.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# MediSlot/clinic.db and MediSlot/schema.sql
DATABASE_FILE = os.path.join(BASE_DIR, "clinic.db")
SCHEMA_FILE = os.path.join(BASE_DIR, "schema.sql")

# The only three statuses allowed by the database.
ALLOWED_STATUSES = ("Booked", "Done", "Cancelled")


# ============================================================
# CONNECTION AND SETUP
# ============================================================

def get_connection():
    """
    Open a new connection to clinic.db and return it.

    Foreign keys must be turned on for every new connection.
    """
    connection = sqlite3.connect(DATABASE_FILE)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def rows_to_dicts(rows):
    """
    Convert SQLite rows into normal Python dictionaries.

    Example:
        [{"id": 1, "name": "Dr. Laila Mahmoud"}, ...]
    """
    result = []
    for row in rows:
        result.append(dict(row))
    return result


def create_database():
    """
    Create clinic.db and all four tables by running schema.sql.

    This is safe to run more than once because schema.sql uses
    "CREATE TABLE IF NOT EXISTS".
    """
    with open(SCHEMA_FILE, "r", encoding="utf-8") as schema_file:
        schema_sql = schema_file.read()

    connection = get_connection()
    try:
        connection.executescript(schema_sql)
        connection.commit()
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


# ============================================================
# VALIDATION HELPERS
# ============================================================

def validate_text(value, field_name):
    """
    Make sure required text is a non-empty string.
    """
    if not isinstance(value, str):
        raise ValueError(field_name + " must be text.")
    if value.strip() == "":
        raise ValueError(field_name + " cannot be empty.")


def validate_phone(phone):
    """
    The phone must be exactly 11 characters and every character
    must be a digit from 0 to 9.
    """
    if not isinstance(phone, str) or len(phone) != 11:
        raise ValueError("Phone number must contain exactly 11 digits.")

    for character in phone:
        if character < "0" or character > "9":
            raise ValueError("Phone number must contain exactly 11 digits.")


def validate_birth_year(birth_year):
    """
    Birth year must be a whole number in a reasonable range.
    """
    if not isinstance(birth_year, int):
        raise ValueError("Birth year must be a whole number.")
    if birth_year < 1900 or birth_year > 2100:
        raise ValueError("Birth year must be between 1900 and 2100.")


def matches_date_format(value, format_string):
    """
    Return True only when value is text in the exact required format.

    The formatted round trip is important: "9:00" is rejected when
    the required format is "HH:MM", because the result would be "09:00".
    """
    if not isinstance(value, str):
        return False

    try:
        parsed_value = datetime.strptime(value, format_string)
    except ValueError:
        return False

    return parsed_value.strftime(format_string) == value


def validate_doctor_data(name, specialty, shift_start, shift_end):
    """
    Check all doctor fields before an INSERT or UPDATE.
    """
    validate_text(name, "Doctor name")
    validate_text(specialty, "Specialty")

    if not matches_date_format(shift_start, "%H:%M"):
        raise ValueError("shift_start must use the HH:MM format.")

    if not matches_date_format(shift_end, "%H:%M"):
        raise ValueError("shift_end must use the HH:MM format.")


def validate_patient_data(name, phone, birth_year):
    """
    Check all patient fields before an INSERT or UPDATE.
    """
    validate_text(name, "Patient name")
    validate_phone(phone)
    validate_birth_year(birth_year)


def validate_status(status):
    """
    Only Booked, Done and Cancelled are allowed.
    """
    if status not in ALLOWED_STATUSES:
        raise ValueError("Status must be Booked, Done, or Cancelled.")


def validate_appointment_data(slot_time, status):
    """
    Check appointment fields before an INSERT or UPDATE.
    """
    if not matches_date_format(slot_time, "%Y-%m-%d %H:%M"):
        raise ValueError("slot_time must use the YYYY-MM-DD HH:MM format.")

    validate_status(status)


# ============================================================
# DOCTORS
# ============================================================

def add_doctor(name, specialty, shift_start, shift_end):
    """
    Add a doctor and return the new doctor id.
    """
    validate_doctor_data(name, specialty, shift_start, shift_end)

    connection = get_connection()
    try:
        cursor = connection.execute(
            """
            INSERT INTO doctors (name, specialty, shift_start, shift_end)
            VALUES (?, ?, ?, ?)
            """,
            (name, specialty, shift_start, shift_end)
        )
        connection.commit()
        return cursor.lastrowid
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_all_doctors():
    """
    Return every doctor as a list of dictionaries, ordered by name.
    """
    connection = get_connection()
    try:
        rows = connection.execute(
            "SELECT * FROM doctors ORDER BY name, id"
        ).fetchall()
        return rows_to_dicts(rows)
    finally:
        connection.close()


def find_doctor(doctor_id):
    """
    Return one doctor dictionary, or None if the id does not exist.
    """
    connection = get_connection()
    try:
        row = connection.execute(
            "SELECT * FROM doctors WHERE id = ?",
            (doctor_id,)
        ).fetchone()

        if row is None:
            return None
        return dict(row)
    finally:
        connection.close()


def update_doctor(doctor_id, name, specialty, shift_start, shift_end):
    """
    Update all doctor fields.
    Return True if a doctor was updated, or False if the id does not exist.
    """
    validate_doctor_data(name, specialty, shift_start, shift_end)

    connection = get_connection()
    try:
        cursor = connection.execute(
            """
            UPDATE doctors
            SET name = ?, specialty = ?, shift_start = ?, shift_end = ?
            WHERE id = ?
            """,
            (name, specialty, shift_start, shift_end, doctor_id)
        )
        connection.commit()
        return cursor.rowcount > 0
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


def delete_doctor(doctor_id):
    """
    Delete a doctor.
    Return True if deleted, or False if the id is missing or the doctor
    still has appointments.
    """
    connection = get_connection()
    try:
        cursor = connection.execute(
            "DELETE FROM doctors WHERE id = ?",
            (doctor_id,)
        )
        connection.commit()
        return cursor.rowcount > 0
    except sqlite3.IntegrityError:
        # A foreign key still points to this doctor.
        connection.rollback()
        return False
    finally:
        connection.close()


# ============================================================
# PATIENTS
# ============================================================

def add_patient(name, phone, birth_year):
    """
    Add a patient and return the new patient id.

    Raises sqlite3.IntegrityError if the phone number is already used.
    """
    validate_patient_data(name, phone, birth_year)

    connection = get_connection()
    try:
        cursor = connection.execute(
            """
            INSERT INTO patients (name, phone, birth_year)
            VALUES (?, ?, ?)
            """,
            (name, phone, birth_year)
        )
        connection.commit()
        return cursor.lastrowid
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_all_patients():
    """
    Return every patient as a list of dictionaries, ordered by name.
    """
    connection = get_connection()
    try:
        rows = connection.execute(
            "SELECT * FROM patients ORDER BY name, id"
        ).fetchall()
        return rows_to_dicts(rows)
    finally:
        connection.close()


def find_patient(patient_id):
    """
    Return one patient dictionary, or None if the id does not exist.
    """
    connection = get_connection()
    try:
        row = connection.execute(
            "SELECT * FROM patients WHERE id = ?",
            (patient_id,)
        ).fetchone()

        if row is None:
            return None
        return dict(row)
    finally:
        connection.close()


def find_patient_by_phone(phone):
    """
    Return one patient using the unique phone number, or None.
    """
    connection = get_connection()
    try:
        row = connection.execute(
            "SELECT * FROM patients WHERE phone = ?",
            (phone,)
        ).fetchone()

        if row is None:
            return None
        return dict(row)
    finally:
        connection.close()


def search_patients_by_name(name):
    """
    Search patients by part of the name, for example "Ahmed".
    Return a list of dictionaries (possibly empty).
    """
    validate_text(name, "Search name")

    # The % characters are added to the parameter, not to the SQL string.
    search_text = "%" + name + "%"

    connection = get_connection()
    try:
        rows = connection.execute(
            """
            SELECT * FROM patients
            WHERE name LIKE ?
            ORDER BY name, id
            """,
            (search_text,)
        ).fetchall()
        return rows_to_dicts(rows)
    finally:
        connection.close()


def update_patient(patient_id, name, phone, birth_year):
    """
    Update all patient fields.
    Return True if updated, or False if the id does not exist.

    Raises sqlite3.IntegrityError if the new phone belongs to another patient.
    """
    validate_patient_data(name, phone, birth_year)

    connection = get_connection()
    try:
        cursor = connection.execute(
            """
            UPDATE patients
            SET name = ?, phone = ?, birth_year = ?
            WHERE id = ?
            """,
            (name, phone, birth_year, patient_id)
        )
        connection.commit()
        return cursor.rowcount > 0
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


def delete_patient(patient_id):
    """
    Delete a patient.
    Return True if deleted, or False if the id is missing or the patient
    still has appointments or visit notes.
    """
    connection = get_connection()
    try:
        cursor = connection.execute(
            "DELETE FROM patients WHERE id = ?",
            (patient_id,)
        )
        connection.commit()
        return cursor.rowcount > 0
    except sqlite3.IntegrityError:
        # A foreign key still points to this patient.
        connection.rollback()
        return False
    finally:
        connection.close()


# ============================================================
# APPOINTMENTS
# ============================================================

def add_appointment(doctor_id, patient_id, slot_time, status="Booked"):
    """
    Add an appointment and return the new appointment id.

    slot_time must be YYYY-MM-DD HH:MM.
    Raises sqlite3.IntegrityError if:
        - the doctor does not exist,
        - the patient does not exist,
        - the same doctor already has an active appointment at that time.
    """
    validate_appointment_data(slot_time, status)

    connection = get_connection()
    try:
        cursor = connection.execute(
            """
            INSERT INTO appointments (doctor_id, patient_id, slot_time, status)
            VALUES (?, ?, ?, ?)
            """,
            (doctor_id, patient_id, slot_time, status)
        )
        connection.commit()
        return cursor.lastrowid
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


def find_appointment(appointment_id):
    """
    Return one appointment dictionary, or None if the id does not exist.

    The dictionary contains the appointment columns plus doctor_name,
    doctor_specialty, patient_name and patient_phone for easy display.
    """
    connection = get_connection()
    try:
        row = connection.execute(
            """
            SELECT
                a.id,
                a.doctor_id,
                a.patient_id,
                a.slot_time,
                a.status,
                d.name AS doctor_name,
                d.specialty AS doctor_specialty,
                p.name AS patient_name,
                p.phone AS patient_phone
            FROM appointments a
            JOIN doctors d ON d.id = a.doctor_id
            JOIN patients p ON p.id = a.patient_id
            WHERE a.id = ?
            """,
            (appointment_id,)
        ).fetchone()

        if row is None:
            return None
        return dict(row)
    finally:
        connection.close()


def get_all_appointments():
    """
    Return every appointment, ordered by slot time.

    Each dictionary contains the appointment columns plus doctor_name,
    doctor_specialty, patient_name and patient_phone.
    """
    connection = get_connection()
    try:
        rows = connection.execute(
            """
            SELECT
                a.id,
                a.doctor_id,
                a.patient_id,
                a.slot_time,
                a.status,
                d.name AS doctor_name,
                d.specialty AS doctor_specialty,
                p.name AS patient_name,
                p.phone AS patient_phone
            FROM appointments a
            JOIN doctors d ON d.id = a.doctor_id
            JOIN patients p ON p.id = a.patient_id
            ORDER BY a.slot_time, a.id
            """
        ).fetchall()
        return rows_to_dicts(rows)
    finally:
        connection.close()


def appointments_by_day(doctor_id, date_text):
    """
    Return one doctor's appointments on one day.

    date_text must be YYYY-MM-DD, for example "2026-12-05".
    """
    if not matches_date_format(date_text, "%Y-%m-%d"):
        raise ValueError("date_text must use the YYYY-MM-DD format.")

    connection = get_connection()
    try:
        rows = connection.execute(
            """
            SELECT
                a.id,
                a.doctor_id,
                a.patient_id,
                a.slot_time,
                a.status,
                d.name AS doctor_name,
                d.specialty AS doctor_specialty,
                p.name AS patient_name,
                p.phone AS patient_phone
            FROM appointments a
            JOIN doctors d ON d.id = a.doctor_id
            JOIN patients p ON p.id = a.patient_id
            WHERE a.doctor_id = ? AND date(a.slot_time) = ?
            ORDER BY a.slot_time, a.id
            """,
            (doctor_id, date_text)
        ).fetchall()
        return rows_to_dicts(rows)
    finally:
        connection.close()


def update_appointment(appointment_id, slot_time, status):
    """
    Update the time and status of one appointment.

    This function does not change doctor_id or patient_id.
    Return True if updated, or False if the appointment id does not exist.
    """
    validate_appointment_data(slot_time, status)

    connection = get_connection()
    try:
        cursor = connection.execute(
            """
            UPDATE appointments
            SET slot_time = ?, status = ?
            WHERE id = ?
            """,
            (slot_time, status, appointment_id)
        )
        connection.commit()
        return cursor.rowcount > 0
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


def update_appointment_status(appointment_id, status):
    """
    Change only the status of one appointment.
    Return True if updated, or False if the appointment id does not exist.
    """
    validate_status(status)

    connection = get_connection()
    try:
        cursor = connection.execute(
            "UPDATE appointments SET status = ? WHERE id = ?",
            (status, appointment_id)
        )
        connection.commit()
        return cursor.rowcount > 0
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


def delete_appointment(appointment_id):
    """
    Delete one appointment.
    Return True if deleted, or False if the id does not exist.
    """
    connection = get_connection()
    try:
        cursor = connection.execute(
            "DELETE FROM appointments WHERE id = ?",
            (appointment_id,)
        )
        connection.commit()
        return cursor.rowcount > 0
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_patient_history(patient_id):
    """
    Return all appointments of one patient, newest first.

    Each dictionary contains the appointment columns plus doctor_name,
    doctor_specialty, patient_name and patient_phone.
    """
    connection = get_connection()
    try:
        rows = connection.execute(
            """
            SELECT
                a.id,
                a.doctor_id,
                a.patient_id,
                a.slot_time,
                a.status,
                d.name AS doctor_name,
                d.specialty AS doctor_specialty,
                p.name AS patient_name,
                p.phone AS patient_phone
            FROM appointments a
            JOIN doctors d ON d.id = a.doctor_id
            JOIN patients p ON p.id = a.patient_id
            WHERE a.patient_id = ?
            ORDER BY a.slot_time DESC, a.id DESC
            """,
            (patient_id,)
        ).fetchall()
        return rows_to_dicts(rows)
    finally:
        connection.close()


# ============================================================
# VISIT NOTES
# ============================================================

def add_visit_note(patient_id, date, diagnosis):
    """
    Add a visit note and return the new note id.

    date must be YYYY-MM-DD.
    This function does not decide when a note is allowed; that rule
    belongs to the Logic Layer.

    Raises sqlite3.IntegrityError if the patient does not exist.
    """
    if not matches_date_format(date, "%Y-%m-%d"):
        raise ValueError("Visit note date must use the YYYY-MM-DD format.")
    validate_text(diagnosis, "Diagnosis")

    connection = get_connection()
    try:
        cursor = connection.execute(
            """
            INSERT INTO visit_notes (patient_id, date, diagnosis)
            VALUES (?, ?, ?)
            """,
            (patient_id, date, diagnosis)
        )
        connection.commit()
        return cursor.lastrowid
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_visit_notes(patient_id):
    """
    Return all visit notes of one patient, newest first.
    """
    connection = get_connection()
    try:
        rows = connection.execute(
            """
            SELECT id, patient_id, date, diagnosis
            FROM visit_notes
            WHERE patient_id = ?
            ORDER BY date DESC, id DESC
            """,
            (patient_id,)
        ).fetchall()
        return rows_to_dicts(rows)
    finally:
        connection.close()


def delete_visit_note(note_id):
    """
    Delete one visit note.
    Return True if deleted, or False if the id does not exist.
    """
    connection = get_connection()
    try:
        cursor = connection.execute(
            "DELETE FROM visit_notes WHERE id = ?",
            (note_id,)
        )
        connection.commit()
        return cursor.rowcount > 0
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


# ============================================================
# SAMPLE DATA
# ============================================================

def insert_sample_data():
    """
    Insert 3 sample doctors and 5 sample patients.

    Before every insert we check whether that row already exists.
    Calling this function many times therefore does not create duplicates.
    """
    sample_doctors = [
        ("Dr. Laila Mahmoud", "Pediatrics", "09:00", "17:00"),
        ("Dr. Karim Fathy", "Cardiology", "10:00", "18:00"),
        ("Dr. Hana Mostafa", "Dermatology", "08:00", "14:00")
    ]

    sample_patients = [
        ("Ahmed Sameh", "01012345678", 1990),
        ("Mariam Adel", "01123456789", 1996),
        ("Youssef Tarek", "01234567890", 1987),
        ("Nour Hassan", "01098765432", 2001),
        ("Salma Ibrahim", "01187654321", 1982)
    ]

    connection = get_connection()
    try:
        for doctor in sample_doctors:
            name = doctor[0]
            specialty = doctor[1]

            existing = connection.execute(
                "SELECT id FROM doctors WHERE name = ? AND specialty = ?",
                (name, specialty)
            ).fetchone()

            if existing is None:
                connection.execute(
                    """
                    INSERT INTO doctors (name, specialty, shift_start, shift_end)
                    VALUES (?, ?, ?, ?)
                    """,
                    doctor
                )

        for patient in sample_patients:
            phone = patient[1]

            existing = connection.execute(
                "SELECT id FROM patients WHERE phone = ?",
                (phone,)
            ).fetchone()

            if existing is None:
                connection.execute(
                    """
                    INSERT INTO patients (name, phone, birth_year)
                    VALUES (?, ?, ?)
                    """,
                    patient
                )

        connection.commit()
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


# ============================================================
# RUN THIS FILE DIRECTLY TO PREPARE THE DATABASE
# ============================================================

if __name__ == "__main__":
    create_database()
    insert_sample_data()

    print("Database is ready:", DATABASE_FILE)
    print("Doctors:", len(get_all_doctors()))
    print("Patients:", len(get_all_patients()))

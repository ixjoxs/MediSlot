"""
MediSlot - Clinic Appointment Scheduler
Database layer (SQLite)

Student: Abdelrahman Mohamed Ali

Other team members import this file and call its functions.
All SQL values are passed with "?" placeholders.
"""

import os
import sqlite3


BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Tests may change database.DB_PATH to use an isolated temporary database.
DB_PATH = os.path.join(BASE_DIR, "clinic.db")
SCHEMA_FILE = os.path.join(BASE_DIR, "schema.sql")

# The only statuses allowed in the database.
STATUSES = ("Booked", "Done", "Cancelled")


# ============================================================
# CONNECTION AND SETUP
# ============================================================

def get_connection():
    """Open a connection and turn on foreign keys."""
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def rows_to_dicts(rows):
    """Convert database rows to a list of normal dictionaries."""
    result = []
    for row in rows:
        result.append(dict(row))
    return result


def create_database():
    """Create clinic.db and its tables by running schema.sql."""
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
# FOUR SMALL HELPERS FOR DATABASE OPERATIONS
# ============================================================

def insert_row(sql, parameters):
    """Run an INSERT, save it, and return the new row id."""
    connection = get_connection()
    try:
        cursor = connection.execute(sql, parameters)
        connection.commit()
        return cursor.lastrowid
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


def change_rows(sql, parameters):
    """Run an UPDATE or DELETE. Return True if a row was changed."""
    connection = get_connection()
    try:
        cursor = connection.execute(sql, parameters)
        connection.commit()
        return cursor.rowcount > 0
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


def fetch_all(sql, parameters=()):
    """Run a SELECT and return all rows as dictionaries."""
    connection = get_connection()
    try:
        rows = connection.execute(sql, parameters).fetchall()
        return rows_to_dicts(rows)
    finally:
        connection.close()


def fetch_one(sql, parameters=()):
    """Run a SELECT and return one dictionary, or None."""
    connection = get_connection()
    try:
        row = connection.execute(sql, parameters).fetchone()

        if row is None:
            return None
        return dict(row)
    finally:
        connection.close()


# ============================================================
# SMALL VALIDATION HELPERS
# ============================================================

def check_text(value, field_name):
    """Required text must be a non-empty string."""
    if not isinstance(value, str) or value.strip() == "":
        raise ValueError(field_name + " cannot be empty.")


def only_digits(text):
    """Return True if the text contains only 0-9 characters."""
    for character in text:
        if character not in "0123456789":
            return False
    return True


def is_valid_phone(phone):
    """Return True only for exactly 11 digits."""
    if not isinstance(phone, str) or len(phone) != 11:
        return False

    return only_digits(phone)


def is_valid_time(value):
    """Return True only for a time written like 09:30."""
    if not isinstance(value, str) or len(value) != 5:
        return False
    if value[2] != ":":
        return False

    hour = value[0:2]
    minute = value[3:5]

    if not only_digits(hour) or not only_digits(minute):
        return False

    return int(hour) < 24 and int(minute) < 60


def is_valid_date(value):
    """Return True only for a date written like 2026-12-05."""
    if not isinstance(value, str) or len(value) != 10:
        return False
    if value[4] != "-" or value[7] != "-":
        return False

    year = value[0:4]
    month = value[5:7]
    day = value[8:10]

    if not only_digits(year) or not only_digits(month) or not only_digits(day):
        return False

    return 1 <= int(month) <= 12 and 1 <= int(day) <= 31


def is_valid_slot(value):
    """Return True only for a slot written like 2026-12-05 09:30."""
    if not isinstance(value, str) or len(value) != 16:
        return False
    if value[10] != " ":
        return False

    return is_valid_date(value[0:10]) and is_valid_time(value[11:16])


# ============================================================
# DOCTORS
# ============================================================

def add_doctor(name, specialty, shift_start, shift_end):
    """Add a doctor and return the new id."""
    check_text(name, "Doctor name")
    check_text(specialty, "Specialty")

    if not is_valid_time(shift_start):
        raise ValueError("shift_start must use the HH:MM format.")
    if not is_valid_time(shift_end):
        raise ValueError("shift_end must use the HH:MM format.")

    return insert_row(
        """
        INSERT INTO doctors (name, specialty, shift_start, shift_end)
        VALUES (?, ?, ?, ?)
        """,
        (name, specialty, shift_start, shift_end)
    )


def get_all_doctors():
    """Return all doctors ordered by name."""
    return fetch_all("SELECT * FROM doctors ORDER BY name, id")


def find_doctor(doctor_id):
    """Return one doctor, or None if it does not exist."""
    return fetch_one(
        "SELECT * FROM doctors WHERE id = ?",
        (doctor_id,)
    )


def update_doctor(doctor_id, name, specialty, shift_start, shift_end):
    """Update a doctor. Return True if the id exists, otherwise False."""
    check_text(name, "Doctor name")
    check_text(specialty, "Specialty")

    if not is_valid_time(shift_start):
        raise ValueError("shift_start must use the HH:MM format.")
    if not is_valid_time(shift_end):
        raise ValueError("shift_end must use the HH:MM format.")

    return change_rows(
        """
        UPDATE doctors
        SET name = ?, specialty = ?, shift_start = ?, shift_end = ?
        WHERE id = ?
        """,
        (name, specialty, shift_start, shift_end, doctor_id)
    )


def delete_doctor(doctor_id):
    """Delete a doctor. Return False if it has appointments."""
    try:
        return change_rows(
            "DELETE FROM doctors WHERE id = ?",
            (doctor_id,)
        )
    except sqlite3.IntegrityError:
        return False


# ============================================================
# PATIENTS
# ============================================================

def add_patient(name, phone, birth_year):
    """Add a patient and return the new id."""
    check_text(name, "Patient name")

    if not is_valid_phone(phone):
        raise ValueError("Phone number must contain exactly 11 digits.")

    if not isinstance(birth_year, int):
        raise ValueError("Birth year must be a whole number.")
    if birth_year < 1900 or birth_year > 2100:
        raise ValueError("Birth year must be between 1900 and 2100.")

    return insert_row(
        """
        INSERT INTO patients (name, phone, birth_year)
        VALUES (?, ?, ?)
        """,
        (name, phone, birth_year)
    )


def get_all_patients():
    """Return all patients ordered by name."""
    return fetch_all("SELECT * FROM patients ORDER BY name, id")


def find_patient(patient_id):
    """Return one patient, or None if it does not exist."""
    return fetch_one(
        "SELECT * FROM patients WHERE id = ?",
        (patient_id,)
    )


def find_patient_by_phone(phone):
    """Return one patient by phone, or None."""
    return fetch_one(
        "SELECT * FROM patients WHERE phone = ?",
        (phone,)
    )


def search_patients_by_name(name):
    """Search patients by part of their name. Return a list."""
    check_text(name, "Search name")

    search_text = "%" + name + "%"

    return fetch_all(
        """
        SELECT * FROM patients
        WHERE name LIKE ?
        ORDER BY name, id
        """,
        (search_text,)
    )


def update_patient(patient_id, name, phone, birth_year):
    """Update a patient. Return True if the id exists, otherwise False."""
    check_text(name, "Patient name")

    if not is_valid_phone(phone):
        raise ValueError("Phone number must contain exactly 11 digits.")

    if not isinstance(birth_year, int):
        raise ValueError("Birth year must be a whole number.")
    if birth_year < 1900 or birth_year > 2100:
        raise ValueError("Birth year must be between 1900 and 2100.")

    return change_rows(
        """
        UPDATE patients
        SET name = ?, phone = ?, birth_year = ?
        WHERE id = ?
        """,
        (name, phone, birth_year, patient_id)
    )


def delete_patient(patient_id):
    """Delete a patient. Return False if appointments or notes exist."""
    try:
        return change_rows(
            "DELETE FROM patients WHERE id = ?",
            (patient_id,)
        )
    except sqlite3.IntegrityError:
        return False


# ============================================================
# APPOINTMENTS
# ============================================================

def add_appointment(doctor_id, patient_id, slot_time, status="Booked"):
    """Add an appointment and return the new id."""
    if not is_valid_slot(slot_time):
        raise ValueError("slot_time must use the YYYY-MM-DD HH:MM format.")
    if status not in STATUSES:
        raise ValueError("Status must be Booked, Done, or Cancelled.")

    return insert_row(
        """
        INSERT INTO appointments (doctor_id, patient_id, slot_time, status)
        VALUES (?, ?, ?, ?)
        """,
        (doctor_id, patient_id, slot_time, status)
    )


def find_appointment(appointment_id):
    """Return one appointment with doctor and patient names, or None."""
    return fetch_one(
        """
        SELECT
            a.*,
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
    )


def get_all_appointments():
    """Return all appointments with doctor and patient names."""
    return fetch_all(
        """
        SELECT
            a.*,
            d.name AS doctor_name,
            d.specialty AS doctor_specialty,
            p.name AS patient_name,
            p.phone AS patient_phone
        FROM appointments a
        JOIN doctors d ON d.id = a.doctor_id
        JOIN patients p ON p.id = a.patient_id
        ORDER BY a.slot_time, a.id
        """
    )


def appointments_by_day(doctor_id, date_text):
    """Return one doctor's appointments on one day (YYYY-MM-DD)."""
    if not is_valid_date(date_text):
        raise ValueError("date_text must use the YYYY-MM-DD format.")

    return fetch_all(
        """
        SELECT
            a.*,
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
    )


def update_appointment(appointment_id, slot_time, status):
    """Change the time and status of one appointment."""
    if not is_valid_slot(slot_time):
        raise ValueError("slot_time must use the YYYY-MM-DD HH:MM format.")
    if status not in STATUSES:
        raise ValueError("Status must be Booked, Done, or Cancelled.")

    return change_rows(
        """
        UPDATE appointments
        SET slot_time = ?, status = ?
        WHERE id = ?
        """,
        (slot_time, status, appointment_id)
    )


def update_appointment_status(appointment_id, status):
    """Change only the status of one appointment."""
    if status not in STATUSES:
        raise ValueError("Status must be Booked, Done, or Cancelled.")

    return change_rows(
        "UPDATE appointments SET status = ? WHERE id = ?",
        (status, appointment_id)
    )


def delete_appointment(appointment_id):
    """Delete one appointment. Return True if it existed."""
    return change_rows(
        "DELETE FROM appointments WHERE id = ?",
        (appointment_id,)
    )


def get_patient_history(patient_id):
    """Return all appointments of one patient, newest first."""
    return fetch_all(
        """
        SELECT
            a.*,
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
    )


# ============================================================
# VISIT NOTES
# ============================================================

def add_visit_note(patient_id, date, diagnosis):
    """Add a visit note and return the new id."""
    if not is_valid_date(date):
        raise ValueError("Visit note date must use the YYYY-MM-DD format.")

    check_text(diagnosis, "Diagnosis")

    return insert_row(
        """
        INSERT INTO visit_notes (patient_id, date, diagnosis)
        VALUES (?, ?, ?)
        """,
        (patient_id, date, diagnosis)
    )


def get_visit_notes(patient_id):
    """Return all notes of one patient, newest first."""
    return fetch_all(
        """
        SELECT id, patient_id, date, diagnosis
        FROM visit_notes
        WHERE patient_id = ?
        ORDER BY date DESC, id DESC
        """,
        (patient_id,)
    )


def delete_visit_note(note_id):
    """Delete one visit note. Return True if it existed."""
    return change_rows(
        "DELETE FROM visit_notes WHERE id = ?",
        (note_id,)
    )


# ============================================================
# SAMPLE DATA
# ============================================================

def insert_sample_data():
    """Add 3 doctors and 5 patients only if they do not exist."""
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
            existing = connection.execute(
                "SELECT id FROM doctors WHERE name = ? AND specialty = ?",
                (doctor[0], doctor[1])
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
            existing = connection.execute(
                "SELECT id FROM patients WHERE phone = ?",
                (patient[1],)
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
# RUN THIS FILE DIRECTLY
# ============================================================

if __name__ == "__main__":
    create_database()
    insert_sample_data()

    print("Database is ready:", DB_PATH)
    print("Doctors:", len(get_all_doctors()))
    print("Patients:", len(get_all_patients()))

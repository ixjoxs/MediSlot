-- ============================================================
-- MediSlot - Clinic Appointment Scheduler
-- SQLite database schema
-- Student: Abdelrahman Mohamed Ali
--
-- This file is read by database.py (create_database function).
-- You normally do not need to run it by hand.
-- ============================================================

-- SQLite checks foreign keys only when this option is turned on.
PRAGMA foreign_keys = ON;

-- ------------------------------------------------------------
-- Table 1: doctors
-- Stores each doctor and the working shift.
-- shift_start and shift_end must use the HH:MM format.
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS doctors (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL CHECK (length(trim(name)) > 0),
    specialty   TEXT NOT NULL CHECK (length(trim(specialty)) > 0),
    shift_start TEXT NOT NULL
        CHECK (length(shift_start) = 5 AND time(shift_start) IS NOT NULL),
    shift_end   TEXT NOT NULL
        CHECK (length(shift_end) = 5 AND time(shift_end) IS NOT NULL)
);

-- ------------------------------------------------------------
-- Table 2: patients
-- phone must be UNIQUE and exactly 11 digits.
-- The CHECK condition also blocks letters or spaces in the phone.
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS patients (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL CHECK (length(trim(name)) > 0),
    phone      TEXT NOT NULL UNIQUE
        CHECK (length(phone) = 11 AND phone NOT GLOB '*[^0-9]*'),
    birth_year INTEGER NOT NULL
        CHECK (birth_year BETWEEN 1900 AND 2100)
);

-- ------------------------------------------------------------
-- Table 3: appointments
-- doctor_id and patient_id are foreign keys.
--
-- status may only be:
--     'Booked', 'Done', or 'Cancelled'
--
-- slot_time must use the YYYY-MM-DD HH:MM format.
-- The partial UNIQUE index below allows only ONE active
-- appointment for the same doctor and time. Cancelled
-- appointments are excluded, so a cancelled slot can be
-- booked again.
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS appointments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id  INTEGER NOT NULL,
    patient_id INTEGER NOT NULL,
    slot_time  TEXT NOT NULL
        CHECK (length(slot_time) = 16 AND datetime(slot_time) IS NOT NULL),
    status     TEXT NOT NULL DEFAULT 'Booked'
        CHECK (status IN ('Booked', 'Done', 'Cancelled')),
    FOREIGN KEY (doctor_id)  REFERENCES doctors(id)  ON DELETE RESTRICT,
    FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE RESTRICT
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_active_appointment
    ON appointments(doctor_id, slot_time)
    WHERE status IN ('Booked', 'Done');

-- ------------------------------------------------------------
-- Table 4: visit_notes
-- Follows the professor's required structure exactly:
-- patient_id, date, diagnosis.
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS visit_notes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL,
    date       TEXT NOT NULL
        CHECK (length(date) = 10 AND date(date) IS NOT NULL),
    diagnosis  TEXT NOT NULL CHECK (length(trim(diagnosis)) > 0),
    FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE RESTRICT
);

-- ------------------------------------------------------------
-- Normal indexes for common searches.
-- ------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_appointments_doctor
    ON appointments(doctor_id, slot_time);

CREATE INDEX IF NOT EXISTS idx_appointments_patient
    ON appointments(patient_id);

CREATE INDEX IF NOT EXISTS idx_visit_notes_patient
    ON visit_notes(patient_id);

-- ------------------------------------------------------------
-- R4 backstop: one active appointment per patient per day.
-- Cancelled appointments are ignored.
-- The tag 'R4' is a stable internal code for the Logic Layer.
-- ------------------------------------------------------------
CREATE TRIGGER IF NOT EXISTS trg_appointments_r4_insert
BEFORE INSERT ON appointments
WHEN NEW.status IN ('Booked', 'Done')
BEGIN
    SELECT RAISE(ABORT, 'R4')
    WHERE EXISTS (
        SELECT 1
        FROM appointments
        WHERE patient_id = NEW.patient_id
          AND date(slot_time) = date(NEW.slot_time)
          AND status IN ('Booked', 'Done')
    );
END;

CREATE TRIGGER IF NOT EXISTS trg_appointments_r4_update
BEFORE UPDATE OF patient_id, slot_time, status ON appointments
WHEN NEW.status IN ('Booked', 'Done')
BEGIN
    SELECT RAISE(ABORT, 'R4')
    WHERE EXISTS (
        SELECT 1
        FROM appointments
        WHERE patient_id = NEW.patient_id
          AND date(slot_time) = date(NEW.slot_time)
          AND status IN ('Booked', 'Done')
          AND id != OLD.id
    );
END;

-- ------------------------------------------------------------
-- R6 backstop: maximum 16 active appointments per doctor per day.
-- The 16th is allowed; the 17th is rejected.
-- Cancelled appointments are ignored.
-- The tag 'R6' is a stable internal code for the Logic Layer.
-- ------------------------------------------------------------
CREATE TRIGGER IF NOT EXISTS trg_appointments_r6_insert
BEFORE INSERT ON appointments
WHEN NEW.status IN ('Booked', 'Done')
BEGIN
    SELECT RAISE(ABORT, 'R6')
    WHERE (
        SELECT COUNT(*)
        FROM appointments
        WHERE doctor_id = NEW.doctor_id
          AND date(slot_time) = date(NEW.slot_time)
          AND status IN ('Booked', 'Done')
    ) >= 16;
END;

CREATE TRIGGER IF NOT EXISTS trg_appointments_r6_update
BEFORE UPDATE OF doctor_id, slot_time, status ON appointments
WHEN NEW.status IN ('Booked', 'Done')
BEGIN
    SELECT RAISE(ABORT, 'R6')
    WHERE (
        SELECT COUNT(*)
        FROM appointments
        WHERE doctor_id = NEW.doctor_id
          AND date(slot_time) = date(NEW.slot_time)
          AND status IN ('Booked', 'Done')
          AND id != OLD.id
    ) >= 16;
END;

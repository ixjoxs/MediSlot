-- MediSlot: Simple SQLite Database Schema
-- Defines 5 related tables with Primary Keys (PK), Foreign Keys (FK), and simple constraints.

PRAGMA foreign_keys = ON;

-- 1. Doctors table
CREATE TABLE IF NOT EXISTS doctors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    specialty TEXT NOT NULL,
    shift_start TEXT NOT NULL,
    shift_end TEXT NOT NULL,
    CHECK (shift_start < shift_end)
);

-- 2. Patients table (Rule R7: 11-digit unique phone)
CREATE TABLE IF NOT EXISTS patients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT NOT NULL UNIQUE,
    birth_year INTEGER NOT NULL,
    CHECK (length(phone) = 11),
    CHECK (birth_year >= 1900)
);

-- 3. Appointments table (links Doctor + Patient)
CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id INTEGER NOT NULL,
    patient_id INTEGER NOT NULL,
    slot_time TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'booked',
    CHECK (status IN ('booked', 'done', 'cancelled')),
    FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE CASCADE,
    FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE
);

-- Prevent double-booking the same doctor at the same time (Rule R1),
-- while still allowing a cancelled slot to be rebooked or filled from the waiting list.
CREATE UNIQUE INDEX IF NOT EXISTS idx_appointments_active_slot
    ON appointments (doctor_id, slot_time)
    WHERE status != 'cancelled';

-- 4. Visit Notes table (stores patient diagnosis history)
CREATE TABLE IF NOT EXISTS visit_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL,
    doctor_id INTEGER,
    appointment_id INTEGER,
    date TEXT NOT NULL,
    diagnosis TEXT NOT NULL,
    FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE,
    FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE SET NULL,
    FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE SET NULL
);

-- 5. Waiting List table (Bonus: auto-fills cancelled slots)
CREATE TABLE IF NOT EXISTS waiting_list (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id INTEGER NOT NULL,
    patient_id INTEGER NOT NULL,
    slot_time TEXT NOT NULL,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'waiting',
    CHECK (status IN ('waiting', 'fulfilled', 'cancelled')),
    FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE CASCADE,
    FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE
);

-- Prevent the same patient from joining the waiting list twice for the same slot
CREATE UNIQUE INDEX IF NOT EXISTS idx_waiting_list_active
    ON waiting_list (doctor_id, patient_id, slot_time)
    WHERE status = 'waiting';

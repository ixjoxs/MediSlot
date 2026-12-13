# MediSlot — Clinic Appointment Scheduler

A complete 3-tier **Python + SQLite + Gradio** Information System for managing clinic doctors, patients, 30-minute appointment slots, visit diagnosis notes, automated waiting-list backfill, and daily CSV reporting.

---

## 1. Project Structure

```text
iS Project/
├── app.py                   # Entry point (launches Gradio UI)
├── test_console.py          # Console test suite (9 tests)
├── requirements.txt         # Python dependencies
├── README.md                # Project plan, docs & 2-minute demo script
├── data/                    # Data Tier
│   ├── __init__.py
│   ├── schema.sql           # SQLite tables, PK/FK & constraints
│   ├── database.py          # Database class (CRUD & queries)
│   └── seed.py              # Sample data seeder
├── logic/                   # Logic Tier
│   ├── __init__.py
│   ├── models.py            # OOP models & ValidationError
│   └── service.py           # AppointmentService (R1–R8 + CSV + waitlist)
├── ui/                      # UI Tier
│   ├── __init__.py
│   └── main_ui.py           # Gradio screens & notifications
└── diagrams/                # 4 UML / DFD Diagrams
    ├── 1_use_case.svg
    ├── 2_activity.svg
    ├── 3_sequence.svg
    └── 4_dfd.svg
```

---

## 2. Analysis Plan (Step 1)

### Problem Statement
Paper-based reception booking leads to double-booked doctors, missed shift boundaries, last-minute empty slots, and scattered patient visit histories. **MediSlot** enforces scheduling rules automatically in a 3-tier Python architecture backed by SQLite.

### System Users
- **Receptionist**: Registers/searches patients, books appointments, cancels visits, manages waiting-list entries.
- **Doctor**: Views daily schedule timeline and records post-visit diagnosis notes.
- **Clinic Admin**: Manages doctors & shift hours and exports daily schedule CSV reports.

### Core Use Cases
1. **Book Appointment**: Select doctor, date, free 30-minute slot, and patient with automatic conflict/shift/cap validation.
2. **Cancel Appointment**: Cancel an appointment at least 2 hours before the slot, triggering automatic waiting-list backfill.
3. **View Day Schedule & Export CSV**: Inspect doctor timeline (`Booked/Done`, `Free`, `Cancelled` summary), record visit notes, and export daily CSV reports.

---

## 3. Business Rules Enforced (R1–R8)

| Rule ID | Business Rule | Tier | User Message |
| :--- | :--- | :--- | :--- |
| **R1** | Same doctor + same slot is rejected | Logic & Data | `Slot is already booked for this doctor` |
| **R2** | Slot must fall inside the doctor's shift | Logic | `Slot ... is outside <Doctor>'s shift` |
| **R3** | Cancel only 2+ hours before the slot | Logic | `Cancel only allowed 2+ hours before the slot` |
| **R4** | A patient cannot hold two appointments on the same day | Logic | `You already have a visit that day` |
| **R5** | Appointments last 30 minutes and start on `:00` or `:30` | Logic | `Pick a 30-minute slot` |
| **R6** | A doctor has at most 16 appointments per day | Logic | `Doctor is fully booked` |
| **R7** | Phone number must be 11 digits and unique | Data & Model | `Phone already registered` / `Phone number must be 11 digits` |
| **R8** | Visit notes can only be added after the visit time | Logic | `Visit has not happened yet` |
| **Bonus** | Waiting list automatically fills a cancelled slot (FIFO) | Logic & Data | `Waitlist auto-fill: booked <Patient>!` |

---

## 4. Setup & Run Instructions

### Prerequisites
- Python 3.10+ (tested on Python 3.14.2)

### Install Dependencies
```bash
pip install -r requirements.txt
```

### Run Console Tests
```bash
python test_console.py
```

### Launch Web Application (Gradio)
```bash
python app.py
```
Then open the local URL printed in the terminal (typically `http://127.0.0.1:7860`). On first run, [`data/seed.py`](data/seed.py) automatically populates 3 doctors, 5 patients, sample appointments, visit notes, and a waitlist entry in `data/medislot.db`.

---

## 5. Diagrams (4 Required Deliverables)

All 4 diagrams are located in `diagrams/`:
1. **Use Case Diagram**: [`diagrams/1_use_case.svg`](diagrams/1_use_case.svg)
2. **Activity Diagram**: [`diagrams/2_activity.svg`](diagrams/2_activity.svg)
3. **Sequence Diagram**: [`diagrams/3_sequence.svg`](diagrams/3_sequence.svg)
4. **Data Flow Diagram**: [`diagrams/4_dfd.svg`](diagrams/4_dfd.svg)

---

## 6. Two-Minute Demo Script

1. **0:00 – 0:25 | Overview & Seeded Schedule**: Run `python app.py` and show the **Schedule** tab for `Dr. Hana (Cardiology)` with the `Booked/Done | Free | Cancelled` summary and day table.
2. **0:25 – 0:55 | Booking & Rule Enforcement (Book Tab)**:
   - Book a free `:00`/`:30` slot -> `gr.Info` confirmation appears and the **Schedule** table updates.
   - Try booking the same slot again (**R1**) or entering `10:15` (**R5**) or `20:00` (**R2**) -> `gr.Error` blocks invalid bookings cleanly.
3. **0:55 – 1:25 | Cancellation + Waitlist Auto-Fill**:
   - Switch to **Schedule** for tomorrow's `10:30` slot (where `Nour Hassan` is on the waiting list), click **Cancel Appointment** -> `gr.Info` announces cancellation **and** automatic waitlist booking!
4. **1:25 – 1:50 | Patient File, Visit Note & CSV Export**:
   - Open **Patients**, search `Sara`, show her visit history table, test registering a duplicate 11-digit phone (**R7** -> `gr.Error`), then click **Export Daily CSV** on the **Schedule** tab.
5. **1:50 – 2:00 | Automated Console Tests**: Run `python test_console.py` to show all 9 test suites passing.

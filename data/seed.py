"""
Sample Data Seeder (Step 1 of the Roadmap)
-----------------------------------------
Adds 3 doctors, 5 patients, past visit notes, today's bookings,
and 1 waitlist entry when the database is empty.
"""

from datetime import datetime, timedelta

from data.database import Database
from logic.service import AppointmentService


def seed_if_empty(db):
    """Fill the database with sample clinic data only if it has no records yet."""
    if db.list_doctors() or db.list_patients():
        return False

    service = AppointmentService(db)

    # 1. Create 3 sample doctors
    dr_hana = service.add_doctor("Dr. Hana", "Cardiology", "09:00", "17:00")
    dr_omar = service.add_doctor("Dr. Omar", "Pediatrics", "10:00", "18:00")
    dr_karim = service.add_doctor("Dr. Karim", "Orthopedics", "09:00", "15:00")

    # 2. Create 5 sample patients (with valid 11-digit phones)
    sara = service.register_patient("Sara Ali", "01012345678", 1998)
    omar = service.register_patient("Omar Khaled", "01023456789", 1992)
    mona = service.register_patient("Mona Samir", "01134567890", 1989)
    youssef = service.register_patient("Youssef Adel", "01245678901", 2001)
    nour = service.register_patient("Nour Hassan", "01556789012", 1995)

    # Dates relative to today so the demo always looks up-to-date
    today = datetime.now().strftime("%Y-%m-%d")
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    past_1 = (datetime.now() - timedelta(days=20)).strftime("%Y-%m-%d")
    past_2 = (datetime.now() - timedelta(days=65)).strftime("%Y-%m-%d")
    past_3 = (datetime.now() - timedelta(days=120)).strftime("%Y-%m-%d")

    # 3. Past completed visits + diagnosis notes (passes Rule R8)
    a1 = db.add_appointment(dr_hana.id, sara.id, f"{past_1} 10:00", "done")
    service.add_visit_note(sara.id, "Seasonal Flu - rest and fluids", appointment_id=a1.id)

    a2 = db.add_appointment(dr_omar.id, sara.id, f"{past_2} 11:00", "done")
    service.add_visit_note(sara.id, "Routine Checkup - all normal", appointment_id=a2.id)

    a3 = db.add_appointment(dr_hana.id, sara.id, f"{past_3} 09:30", "done")
    service.add_visit_note(sara.id, "Seasonal Allergy - antihistamine", appointment_id=a3.id)

    a4 = db.add_appointment(dr_karim.id, omar.id, f"{past_1} 09:00", "done")
    service.add_visit_note(omar.id, "Knee sprain - physical therapy", appointment_id=a4.id)

    # 4. Today's schedule (booked + 1 cancelled to show KPI counts)
    service.book(dr_hana.id, omar.id, f"{today} 09:00")
    service.book(dr_hana.id, mona.id, f"{today} 09:30")
    service.book(dr_hana.id, sara.id, f"{today} 10:30")
    db.add_appointment(dr_hana.id, youssef.id, f"{today} 11:00", "cancelled")

    service.book(dr_omar.id, nour.id, f"{today} 12:00")
    service.book(dr_karim.id, youssef.id, f"{tomorrow} 10:00")

    # 5. Waitlist demo setup: Sara booked tomorrow 10:30, Nour is waiting for that slot
    service.book(dr_hana.id, sara.id, f"{tomorrow} 10:30")
    service.join_waitlist(dr_hana.id, nour.id, f"{tomorrow} 10:30")

    return True


if __name__ == "__main__":
    db = Database()
    if seed_if_empty(db):
        print("Sample data added.")
    else:
        print("Database already has data.")

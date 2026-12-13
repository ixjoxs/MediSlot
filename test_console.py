"""
Console Test Suite (Step 6 of the Roadmap)
------------------------------------------
Run: python test_console.py
Tests all 8 business rules (R1-R8), bad inputs, waiting list auto-fill, and CSV export
using a temporary SQLite database so your real data is never affected.
"""

import csv
import os
import tempfile
from datetime import datetime, timedelta

from data.database import Database
from logic.models import ValidationError
from logic.service import AppointmentService


def run_tests():
    # Create a temporary folder so each test run starts with a clean database
    with tempfile.TemporaryDirectory() as temp_dir:
        db = Database(os.path.join(temp_dir, "test.db"))
        service = AppointmentService(db)

        # Add test doctors and patients
        dr_hana = service.add_doctor("Dr. Hana", "Cardiology", "09:00", "17:00")
        dr_omar = service.add_doctor("Dr. Omar", "Pediatrics", "10:00", "19:00")

        p1 = service.register_patient("Sara Ali", "01012345678", 1998)
        p2 = service.register_patient("Omar Khaled", "01023456789", 1992)
        p3 = service.register_patient("Mona Samir", "01134567890", 1990)

        day = (datetime.now() + timedelta(days=5)).strftime("%Y-%m-%d")

        # ----------------------------------------------------------
        # Test 1 (Rule R1): Same doctor + same slot twice -> REJECTED
        # ----------------------------------------------------------
        appt1 = service.book(dr_hana.id, p1.id, f"{day} 10:00")
        assert appt1.status == "booked"
        try:
            service.book(dr_hana.id, p2.id, f"{day} 10:00")
            assert False, "Should have rejected double booking"
        except ValidationError as err:
            assert "already booked" in str(err).lower()
        print("[PASS] Test 1 (R1): Double booking rejected")

        # ----------------------------------------------------------
        # Test 2 (Rule R2): Slot outside doctor shift -> REJECTED
        # ----------------------------------------------------------
        try:
            service.book(dr_hana.id, p2.id, f"{day} 18:00")  # Dr. Hana ends at 17:00
            assert False, "Should have rejected slot outside shift"
        except ValidationError as err:
            assert "outside" in str(err).lower()
        print("[PASS] Test 2 (R2): Outside shift rejected")

        # ----------------------------------------------------------
        # Test 3 (Rule R3): Cancel 1 hour before slot -> REJECTED
        # ----------------------------------------------------------
        slot_dt = datetime.strptime(appt1.slot_time, "%Y-%m-%d %H:%M")
        try:
            service.cancel(appt1.id, now=slot_dt - timedelta(hours=1))
            assert False, "Should have rejected late cancellation"
        except ValidationError as err:
            assert "2+ hours" in str(err)
        print("[PASS] Test 3 (R3): Late cancel (1 hour before) rejected")

        # ----------------------------------------------------------
        # Test 4 (Rule R4): Patient cannot book 2 visits same day
        # ----------------------------------------------------------
        try:
            service.book(dr_omar.id, p1.id, f"{day} 11:00")
            assert False, "Should have rejected second visit same day"
        except ValidationError as err:
            assert str(err) == "You already have a visit that day"
        print("[PASS] Test 4 (R4): Two visits on same day rejected")

        # ----------------------------------------------------------
        # Test 5 (Rule R5): Slot must start on :00 or :30
        # ----------------------------------------------------------
        try:
            service.book(dr_hana.id, p2.id, f"{day} 10:15")
            assert False, "Should have rejected :15 slot"
        except ValidationError as err:
            assert str(err) == "Pick a 30-minute slot"
        print("[PASS] Test 5 (R5): Non-30-min slot rejected")

        # ----------------------------------------------------------
        # Test 6 (Rule R6): Doctor can have at most 16 visits per day
        # ----------------------------------------------------------
        busy_day = (datetime.now() + timedelta(days=10)).strftime("%Y-%m-%d")
        dr_busy = service.add_doctor("Dr. Busy", "General", "08:00", "20:00")
        for i in range(16):
            pat = service.register_patient(f"Patient {i}", f"012000000{i:02d}", 1990)
            hour = 8 + (i // 2)
            minute = 30 if i % 2 == 1 else 0
            service.book(dr_busy.id, pat.id, f"{busy_day} {hour:02d}:{minute:02d}")

        pat_17 = service.register_patient("Patient 17", "01200000099", 1991)
        try:
            service.book(dr_busy.id, pat_17.id, f"{busy_day} 16:00")
            assert False, "Should have rejected 17th visit"
        except ValidationError as err:
            assert str(err) == "Doctor is fully booked"
        print("[PASS] Test 6 (R6): 17th visit in one day rejected")

        # ----------------------------------------------------------
        # Test 7 (Rule R7 & Bad Input): Phone & date validation
        # ----------------------------------------------------------
        try:
            service.register_patient("Short Phone", "12345", 1995)
            assert False, "Should have rejected short phone"
        except ValidationError as err:
            assert "11 digits" in str(err)

        try:
            service.register_patient("Same Phone", "01012345678", 1995)
            assert False, "Should have rejected duplicate phone"
        except ValidationError as err:
            assert str(err) == "Phone already registered"

        try:
            service.book(dr_hana.id, p2.id, "bad-date")
            assert False, "Should have rejected bad date"
        except ValidationError:
            pass
        print("[PASS] Test 7 (R7 & Bad Input): Bad phone, duplicate phone, bad date rejected")

        # ----------------------------------------------------------
        # Test 8 (Rule R8): Visit note only allowed after visit time
        # ----------------------------------------------------------
        try:
            service.add_visit_note(p1.id, "Too early", appointment_id=appt1.id, now=slot_dt - timedelta(minutes=10))
            assert False, "Should have rejected note before visit"
        except ValidationError as err:
            assert str(err) == "Visit has not happened yet"

        note = service.add_visit_note(p1.id, "Healthy checkup", appointment_id=appt1.id, now=slot_dt + timedelta(hours=1))
        assert note.id is not None
        assert len(service.get_patient_history(p1.id)) == 1
        print("[PASS] Test 8 (R8): Visit note timing rule verified")

        # ----------------------------------------------------------
        # Test 9 (Bonus): Waiting list auto-fill + CSV export
        # ----------------------------------------------------------
        wl_day = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d")
        booked = service.book(dr_hana.id, p2.id, f"{wl_day} 14:00")
        service.join_waitlist(dr_hana.id, p3.id, f"{wl_day} 14:00")

        # Cancelling 5 hours early succeeds and auto-books p3 from waiting list
        cancelled, auto_filled = service.cancel(
            booked.id,
            now=datetime.strptime(booked.slot_time, "%Y-%m-%d %H:%M") - timedelta(hours=5),
        )
        assert cancelled.status == "cancelled"
        assert auto_filled is not None and auto_filled.patient_id == p3.id

        csv_file = service.export_daily_schedule_csv(wl_day, output_path=os.path.join(temp_dir, "out.csv"))
        with open(csv_file, "r", encoding="utf-8") as f:
            rows = list(csv.reader(f))
        assert len(rows) == 3  # Header + cancelled row + auto-filled row
        print("[PASS] Test 9 (Waitlist & CSV): Auto-fill and CSV export verified")

    print("\nALL 9 CONSOLE TESTS PASSED!")


if __name__ == "__main__":
    run_tests()

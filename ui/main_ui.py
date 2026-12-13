"""
UI Tier - Simple Gradio Interface (MediSlot)
--------------------------------------------
Pure Gradio components with NO custom CSS and NO raw HTML.
Tabs:
1. Book     : book a 30-min slot or join the waiting list
2. Schedule : view day table, cancel visit, add note, export CSV
3. Patients : search, view history, add/update/delete patient
4. Admin    : manage doctors and waiting list
"""

from datetime import datetime

import gradio as gr
import pandas as pd

from data.database import Database
from data.seed import seed_if_empty
from logic.models import ValidationError
from logic.service import AppointmentService

# Setup database, sample data, and logic service
db = Database()
seed_if_empty(db)
service = AppointmentService(db)


# ==========================================================
# SIMPLE HELPER FUNCTIONS
# ==========================================================

def doctor_choices():
    items = []
    for d in service.list_doctors():
        items.append((d.label(), d.id))
    return items


def patient_choices():
    items = []
    for p in service.find_patients(""):
        items.append((f"{p.name} ({p.phone})", p.id))
    return items


def first_value(choices):
    if len(choices) > 0:
        return choices[0][1]
    return None


def patients_df(query=""):
    rows = []
    for p in service.find_patients(query):
        rows.append({"ID": p.id, "Name": p.name, "Phone": p.phone, "Birth Year": p.birth_year})
    return pd.DataFrame(rows, columns=["ID", "Name", "Phone", "Birth Year"])


def doctors_df():
    rows = []
    for d in service.list_doctors():
        rows.append({
            "ID": d.id,
            "Name": d.name,
            "Specialty": d.specialty,
            "Shift Start": d.shift_start,
            "Shift End": d.shift_end,
        })
    return pd.DataFrame(rows, columns=["ID", "Name", "Specialty", "Shift Start", "Shift End"])


def waitlist_df():
    rows = []
    for w in db.list_waitlist():
        rows.append({
            "ID": w.id,
            "Doctor": w.doctor_name,
            "Patient": w.patient_name,
            "Slot Time": w.slot_time,
            "Status": w.status,
        })
    return pd.DataFrame(rows, columns=["ID", "Doctor", "Patient", "Slot Time", "Status"])


def history_df(patient_id):
    if not patient_id:
        return pd.DataFrame(columns=["Date", "Doctor", "Diagnosis"])
    rows = []
    for n in service.get_patient_history(int(patient_id)):
        rows.append({"Date": n.date, "Doctor": n.doctor_name, "Diagnosis": n.diagnosis})
    return pd.DataFrame(rows, columns=["Date", "Doctor", "Diagnosis"])


def schedule_data(doctor_id, date_str):
    """Return summary text, schedule table, and list of active appointments."""
    if not doctor_id:
        empty = pd.DataFrame(columns=["Appointment ID", "Time", "Patient", "Status"])
        return "Booked: 0 | Free: 0 | Cancelled: 0", empty, []

    timeline, stats = service.get_doctor_day_slots(int(doctor_id), date_str.strip())
    summary = f"**Booked/Done:** {stats['today']}  |  **Free:** {stats['free']}  |  **Cancelled:** {stats['cancelled']}"
    df = pd.DataFrame(timeline, columns=["Appointment ID", "Time", "Patient", "Status"])

    active = []
    for row in timeline:
        if row["Appointment ID"] is not None and row["Status"] in ("Booked", "Done"):
            label = f"#{row['Appointment ID']} - {row['Time']} - {row['Patient']} ({row['Status']})"
            active.append((label, row["Appointment ID"]))

    return summary, df, active


# ==========================================================
# BUTTON HANDLERS (try/except catches ValidationError)
# ==========================================================

def on_book(doctor_id, patient_id, date_str, time_str):
    try:
        slot = f"{date_str.strip()} {time_str.strip()}"
        appt = service.book(int(doctor_id), int(patient_id), slot)
    except ValidationError as err:
        raise gr.Error(str(err))
    except Exception:
        raise gr.Error("Please check doctor, patient, date, and time")

    gr.Info(f"Booked #{appt.id}: {appt.patient_name} with {appt.doctor_name} at {appt.slot_time}")
    summary, df, active = schedule_data(doctor_id, date_str)
    return summary, df, gr.update(choices=active, value=first_value(active))


def on_join_waitlist(doctor_id, patient_id, date_str, time_str):
    try:
        slot = f"{date_str.strip()} {time_str.strip()}"
        entry = service.join_waitlist(int(doctor_id), int(patient_id), slot)
    except ValidationError as err:
        raise gr.Error(str(err))

    gr.Info(f"Added {entry.patient_name} to waiting list for {entry.slot_time}")
    return waitlist_df()


def on_show_schedule(doctor_id, date_str):
    try:
        summary, df, active = schedule_data(doctor_id, date_str)
    except ValidationError as err:
        raise gr.Error(str(err))
    return summary, df, gr.update(choices=active, value=first_value(active))


def on_cancel(appt_id, doctor_id, date_str):
    try:
        if appt_id is None:
            raise ValidationError("Select an appointment first")
        cancelled, auto_filled = service.cancel(int(appt_id))
    except ValidationError as err:
        raise gr.Error(str(err))

    msg = f"Cancelled appointment #{cancelled.id}."
    if auto_filled is not None:
        msg += f" Waitlist auto-filled with {auto_filled.patient_name}!"
    gr.Info(msg)

    summary, df, active = schedule_data(doctor_id, date_str)
    return summary, df, gr.update(choices=active, value=first_value(active)), waitlist_df()


def on_add_note(appt_id, diagnosis, doctor_id, date_str, selected_pat):
    try:
        if appt_id is None:
            raise ValidationError("Select an appointment first")
        appt = db.get_appointment(int(appt_id))
        if appt is None:
            raise ValidationError("Appointment not found")
        service.add_visit_note(appt.patient_id, diagnosis, appointment_id=appt.id)
    except ValidationError as err:
        raise gr.Error(str(err))

    gr.Info("Visit note saved.")
    summary, df, active = schedule_data(doctor_id, date_str)
    return "", summary, df, gr.update(choices=active, value=first_value(active)), history_df(selected_pat)


def on_export_csv(doctor_id, date_str):
    try:
        path = service.export_daily_schedule_csv(date_str.strip(), None)
    except ValidationError as err:
        raise gr.Error(str(err))
    gr.Info("CSV exported.")
    return path


def on_find_patient(query):
    matches = service.find_patients(query)
    if len(matches) == 0:
        gr.Warning("No matching patients found")

    choices = []
    for p in matches:
        choices.append((f"{p.name} ({p.phone})", p.id))
    sel = first_value(choices)
    return patients_df(query), gr.update(choices=choices, value=sel), history_df(sel)


def on_add_patient(name, phone, birth_year):
    try:
        pat = service.register_patient(name, phone, int(birth_year))
    except ValidationError as err:
        raise gr.Error(str(err))

    gr.Info(f"Registered {pat.name}.")
    choices = patient_choices()
    dd = gr.update(choices=choices, value=pat.id)
    return "", "", 1995, patients_df(""), dd, dd, history_df(pat.id)


def on_update_patient(patient_id, name, phone, birth_year):
    try:
        if patient_id is None:
            raise ValidationError("Select a patient first")
        pat = service.update_patient(int(patient_id), name, phone, int(birth_year))
    except ValidationError as err:
        raise gr.Error(str(err))

    gr.Info(f"Updated {pat.name}.")
    choices = patient_choices()
    dd = gr.update(choices=choices, value=pat.id)
    return patients_df(""), dd, dd


def on_delete_patient(patient_id):
    try:
        if patient_id is None:
            raise ValidationError("Select a patient first")
        if not service.delete_patient(int(patient_id)):
            raise ValidationError("Patient not found")
    except ValidationError as err:
        raise gr.Error(str(err))

    gr.Info("Patient deleted.")
    choices = patient_choices()
    sel = first_value(choices)
    dd = gr.update(choices=choices, value=sel)
    return patients_df(""), dd, dd, history_df(sel)


def on_add_doctor(name, specialty, shift_start, shift_end):
    try:
        doc = service.add_doctor(name, specialty, shift_start, shift_end)
    except ValidationError as err:
        raise gr.Error(str(err))

    gr.Info(f"Added {doc.label()}.")
    choices = doctor_choices()
    dd = gr.update(choices=choices, value=doc.id)
    return "", "", "09:00", "17:00", doctors_df(), dd, dd, dd


def on_delete_doctor(doctor_id):
    try:
        if doctor_id is None:
            raise ValidationError("Select a doctor first")
        if not service.delete_doctor(int(doctor_id)):
            raise ValidationError("Doctor not found")
    except ValidationError as err:
        raise gr.Error(str(err))

    gr.Info("Doctor deleted.")
    choices = doctor_choices()
    sel = first_value(choices)
    dd = gr.update(choices=choices, value=sel)
    return doctors_df(), dd, dd, dd


def on_remove_waitlist(entry_id):
    try:
        if not db.remove_from_waitlist(int(entry_id)):
            raise ValidationError("Waitlist entry not found")
    except ValidationError as err:
        raise gr.Error(str(err))

    gr.Info("Waitlist entry removed.")
    return waitlist_df()


# ==========================================================
# BUILD THE SIMPLE GRADIO UI
# ==========================================================

def build_app():
    today = datetime.now().strftime("%Y-%m-%d")
    docs = doctor_choices()
    pats = patient_choices()
    first_doc = first_value(docs)
    first_pat = first_value(pats)

    init_summary, init_sched_df, init_active = schedule_data(first_doc, today)

    with gr.Blocks(title="MediSlot - Clinic Appointment Scheduler") as demo:
        gr.Markdown("# MediSlot - Clinic Appointment Scheduler")

        with gr.Tabs():
            # Tab 1: Book
            with gr.Tab("Book"):
                with gr.Row():
                    book_doc = gr.Dropdown(label="Doctor", choices=docs, value=first_doc)
                    book_pat = gr.Dropdown(label="Patient", choices=pats, value=first_pat)
                with gr.Row():
                    book_date = gr.Textbox(label="Date (YYYY-MM-DD)", value=today)
                    book_time = gr.Textbox(label="Time (HH:MM, :00 or :30)", value="10:00")
                with gr.Row():
                    book_btn = gr.Button("Book Appointment", variant="primary")
                    wl_btn = gr.Button("Join Waiting List")

            # Tab 2: Schedule
            with gr.Tab("Schedule"):
                with gr.Row():
                    sched_doc = gr.Dropdown(label="Doctor", choices=docs, value=first_doc)
                    sched_date = gr.Textbox(label="Date (YYYY-MM-DD)", value=today)
                    sched_btn = gr.Button("Show Schedule")

                sched_summary = gr.Markdown(init_summary)
                sched_table = gr.Dataframe(value=init_sched_df, interactive=False, label="Day Schedule")

                with gr.Row():
                    active_dd = gr.Dropdown(label="Select Appointment", choices=init_active, value=first_value(init_active))
                    cancel_btn = gr.Button("Cancel Appointment", variant="stop")

                with gr.Row():
                    note_input = gr.Textbox(label="Diagnosis Note", placeholder="Write diagnosis after visit time...")
                    note_btn = gr.Button("Add Visit Note")

                with gr.Row():
                    csv_btn = gr.Button("Export Daily CSV")
                    csv_file = gr.File(label="CSV Report")

            # Tab 3: Patients
            with gr.Tab("Patients"):
                with gr.Row():
                    search_box = gr.Textbox(label="Search Patient (Name or Phone)")
                    find_btn = gr.Button("Find", variant="primary")

                pat_table = gr.Dataframe(value=patients_df(""), interactive=False, label="Patients")
                pat_dd = gr.Dropdown(label="Selected Patient", choices=pats, value=first_pat)
                hist_table = gr.Dataframe(value=history_df(first_pat), interactive=False, label="Visit History")

                gr.Markdown("### Add / Update / Delete Patient")
                with gr.Row():
                    p_name = gr.Textbox(label="Name")
                    p_phone = gr.Textbox(label="Phone (11 digits)")
                    p_year = gr.Number(label="Birth Year", value=1995, precision=0)
                with gr.Row():
                    p_add = gr.Button("Add Patient", variant="primary")
                    p_upd = gr.Button("Update Selected")
                    p_del = gr.Button("Delete Selected", variant="stop")

            # Tab 4: Admin
            with gr.Tab("Admin"):
                gr.Markdown("### Doctors")
                doc_table = gr.Dataframe(value=doctors_df(), interactive=False)
                with gr.Row():
                    d_name = gr.Textbox(label="Name")
                    d_spec = gr.Textbox(label="Specialty")
                    d_start = gr.Textbox(label="Shift Start", value="09:00")
                    d_end = gr.Textbox(label="Shift End", value="17:00")
                with gr.Row():
                    d_add = gr.Button("Add Doctor", variant="primary")
                    admin_doc_dd = gr.Dropdown(label="Doctor to Delete", choices=docs, value=first_doc)
                    d_del = gr.Button("Delete Doctor", variant="stop")

                gr.Markdown("### Waiting List")
                wl_table = gr.Dataframe(value=waitlist_df(), interactive=False)
                with gr.Row():
                    wl_id = gr.Number(label="Waitlist ID", value=1, precision=0)
                    wl_del = gr.Button("Remove Entry")

        # Connect buttons to functions
        book_btn.click(on_book, [book_doc, book_pat, book_date, book_time], [sched_summary, sched_table, active_dd])
        wl_btn.click(on_join_waitlist, [book_doc, book_pat, book_date, book_time], [wl_table])

        sched_btn.click(on_show_schedule, [sched_doc, sched_date], [sched_summary, sched_table, active_dd])
        sched_doc.change(on_show_schedule, [sched_doc, sched_date], [sched_summary, sched_table, active_dd])
        cancel_btn.click(on_cancel, [active_dd, sched_doc, sched_date], [sched_summary, sched_table, active_dd, wl_table])
        note_btn.click(on_add_note, [active_dd, note_input, sched_doc, sched_date, pat_dd], [note_input, sched_summary, sched_table, active_dd, hist_table])
        csv_btn.click(on_export_csv, [sched_doc, sched_date], [csv_file])

        find_btn.click(on_find_patient, [search_box], [pat_table, pat_dd, hist_table])
        pat_dd.change(history_df, [pat_dd], [hist_table])
        p_add.click(on_add_patient, [p_name, p_phone, p_year], [p_name, p_phone, p_year, pat_table, pat_dd, book_pat, hist_table])
        p_upd.click(on_update_patient, [pat_dd, p_name, p_phone, p_year], [pat_table, pat_dd, book_pat])
        p_del.click(on_delete_patient, [pat_dd], [pat_table, pat_dd, book_pat, hist_table])

        d_add.click(on_add_doctor, [d_name, d_spec, d_start, d_end], [d_name, d_spec, d_start, d_end, doc_table, admin_doc_dd, book_doc, sched_doc])
        d_del.click(on_delete_doctor, [admin_doc_dd], [doc_table, admin_doc_dd, book_doc, sched_doc])
        wl_del.click(on_remove_waitlist, [wl_id], [wl_table])

    return demo

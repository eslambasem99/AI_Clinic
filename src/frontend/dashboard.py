"""Read-only Streamlit dashboard for clinic patients and appointments."""

import sys
from collections import Counter
from pathlib import Path

import streamlit as st


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = PROJECT_ROOT / "src"
for path in (PROJECT_ROOT, SRC_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from services.database import db_manager


def _display_value(value):
    """Use enum values and a consistent format for values in table rows."""
    if hasattr(value, "value"):
        return value.value
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d %H:%M")
    return value


def _load_dashboard_data():
    patients = db_manager.list_patients()
    appointments = db_manager.list_appointments()
    patients_by_id = {patient.id: patient for patient in patients}

    patient_rows = [
        {
            "ID": patient.id,
            "Name": patient.name,
            "Phone": patient.phone,
            "Category": _display_value(patient.category),
            "No-shows": patient.no_show_count,
            "Risk flag": "Yes" if patient.risk_flag else "No",
            "Created": _display_value(patient.created_at),
        }
        for patient in patients
    ]
    appointment_rows = [
        {
            "Appointment ID": appointment.id,
            "Patient": patients_by_id.get(appointment.patient_id).name
            if appointment.patient_id in patients_by_id
            else f"Patient #{appointment.patient_id}",
            "Visit type": _display_value(appointment.visit_type),
            "Scheduled for": _display_value(appointment.scheduled_at),
            "Status": _display_value(appointment.status),
            "Source": _display_value(appointment.source_channel),
            "Notes": appointment.notes or "",
        }
        for appointment in appointments
    ]
    return patient_rows, appointment_rows


def _render_patient_analysis(patient_rows) -> None:
    """Display charts summarizing the patients stored in the database."""
    st.subheader("Patient analysis")

    if not patient_rows:
        st.info("Patient analysis will appear after patients are added.")
        return

    category_counts = Counter(patient["Category"] for patient in patient_rows)
    risk_counts = Counter(
        "At risk" if patient["Risk flag"] == "Yes" else "Not flagged"
        for patient in patient_rows
    )
    no_show_rows = [
        {
            "Patient": f"{patient['Name']} (#{patient['ID']})",
            "No-shows": patient["No-shows"],
        }
        for patient in patient_rows
    ]

    category_chart, risk_chart = st.columns(2)
    with category_chart:
        st.caption("Patients by category")
        st.bar_chart(
            [
                {"Category": category, "Patients": count}
                for category, count in sorted(category_counts.items())
            ],
            x="Category",
            y="Patients",
        )
    with risk_chart:
        st.caption("Risk profile")
        st.bar_chart(
            [
                {"Risk status": status, "Patients": count}
                for status, count in sorted(risk_counts.items())
            ],
            x="Risk status",
            y="Patients",
        )

    st.caption("No-shows by patient")
    st.bar_chart(no_show_rows, x="Patient", y="No-shows")


def _render_appointment_analysis(appointment_rows) -> None:
    """Display charts summarizing the appointments stored in the database."""
    st.subheader("Appointment analysis")

    if not appointment_rows:
        st.info("Appointment analysis will appear after appointments are booked.")
        return

    status_counts = Counter(appointment["Status"] for appointment in appointment_rows)
    visit_type_counts = Counter(
        appointment["Visit type"] for appointment in appointment_rows
    )
    daily_counts = Counter(
        appointment["Scheduled for"].split()[0] for appointment in appointment_rows
    )

    status_chart, visit_type_chart = st.columns(2)
    with status_chart:
        st.caption("Appointments by status")
        st.bar_chart(
            [
                {"Status": status, "Appointments": count}
                for status, count in sorted(status_counts.items())
            ],
            x="Status",
            y="Appointments",
        )
    with visit_type_chart:
        st.caption("Appointments by visit type")
        st.bar_chart(
            [
                {"Visit type": visit_type, "Appointments": count}
                for visit_type, count in sorted(visit_type_counts.items())
            ],
            x="Visit type",
            y="Appointments",
        )

    st.caption("Appointments per day")
    st.bar_chart(
        [
            {"Date": scheduled_date, "Appointments": count}
            for scheduled_date, count in sorted(daily_counts.items())
        ],
        x="Date",
        y="Appointments",
    )


def render_dashboard() -> None:
    """Render the clinic dashboard in the current Streamlit session."""
    st.title("Clinic Dashboard")
    st.caption("Dr. Mohamed Elsenity Clinic")

    with st.sidebar:
        if st.button("Back to chat", use_container_width=True):
            st.session_state.current_view = "chat"
            st.rerun()
        if st.button("Refresh data", use_container_width=True):
            st.rerun()

    try:
        patient_rows, appointment_rows = _load_dashboard_data()
    except Exception:
        st.error("The clinic database could not be loaded. Please try again.")
        return

    patient_tab, appointment_tab = st.tabs(["Patients", "Appointments"])

    with patient_tab:
        st.metric("Patients", len(patient_rows))
        _render_patient_analysis(patient_rows)

        st.subheader("Patient records")
        if patient_rows:
            st.dataframe(patient_rows, use_container_width=True, hide_index=True)
        else:
            st.info("No patients are currently stored in the database.")

    with appointment_tab:
        st.metric("Booked appointments", len(appointment_rows))
        _render_appointment_analysis(appointment_rows)

        st.subheader("Appointment records")
        if appointment_rows:
            st.dataframe(appointment_rows, use_container_width=True, hide_index=True)
        else:
            st.info("No appointments are currently stored in the database.")

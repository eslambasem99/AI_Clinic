from src.services.database import db_manager
from src.services.database.clinic_poc_db import SlotUnavailableError


def is_slot_available(datetime: str) -> bool:
    """Return whether one exact clinic appointment slot is free in SQLite."""
    return db_manager.is_slot_available(datetime)

def check_available_slots(day):
    """Return the clinic's persisted free hourly slots for ``day``."""
    return db_manager.get_available_slots(day)


def book_appointment(patient_name, phone_number, visit_type, preferred_date_time):
    """Book an appointment for a patient."""
    try:
        appointment = db_manager.create_appointment(
            patient_name=patient_name,
            visit_type=visit_type,
            phone_number=phone_number,
            preferred_date_time=preferred_date_time,
        )
    except SlotUnavailableError:
        return {
            "error": "The requested appointment time is no longer available.",
            "preferred_date_time": preferred_date_time,
        }

    return {
        "message": f"Appointment booked for {patient_name} on {preferred_date_time}.",
        "details": {
            "appointment_id": appointment.id,
            "phone_number": phone_number,
            "visit_type": visit_type,
            "preferred_date_time": preferred_date_time,
        },
    }

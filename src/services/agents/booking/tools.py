from src.services.database import db_manager
from src.services.database.clinic_poc_db import (
    InvalidBookingDetailsError,
    InvalidAppointmentTransitionError,
    SlotUnavailableError,
)


def is_slot_available(datetime: str) -> bool:
    """Return whether one exact clinic appointment slot is free in SQLite."""
    return db_manager.is_slot_available(datetime)

def check_available_slots(day):
    """Return persisted free slots for one explicit ISO-8601 date."""
    try:
        return db_manager.get_available_slots(day)
    except InvalidBookingDetailsError as error:
        return {
            "error": str(error),
            "required_format": "YYYY-MM-DD",
        }


def book_appointment(patient_name, phone_number, visit_type, preferred_date_time):
    """Book an appointment for a patient."""
    try:
        appointment = db_manager.create_appointment(
            patient_name=patient_name,
            visit_type=visit_type,
            phone_number=phone_number,
            preferred_date_time=preferred_date_time,
        )
    except (InvalidBookingDetailsError, SlotUnavailableError) as error:
        return {
            "error": str(error),
            "preferred_date_time": preferred_date_time,
        }

    return {
        "success": True,
        "status": appointment.status.value,
        "appointment": {
            "appointment_id": appointment.id,
            "patient_name": appointment.patient_name,
            "phone_number": appointment.phone_number,
            "visit_type": appointment.visit_type,
            "preferred_date_time": appointment.preferred_date_time.isoformat(),
        },
        "patient_message": (
            "Your appointment is registered as pending confirmation. "
            "Please confirm, cancel, or request a new time."
        ),
    }


def confirm_appointment(appointment_id: int):
    """Confirm an existing appointment by its booking ID."""
    try:
        appointment = db_manager.confirm_appointment(appointment_id)
    except InvalidAppointmentTransitionError as error:
        return {"error": str(error)}
    if not appointment:
        return {"error": "Appointment not found."}

    return {
        "message": "Appointment confirmed.",
        "appointment_id": appointment.id,
        "status": appointment.status.value,
    }


def cancel_appointment(appointment_id: int):
    """Cancel an existing appointment and release its slot."""
    try:
        appointment = db_manager.cancel_appointment(appointment_id)
    except InvalidAppointmentTransitionError as error:
        return {"error": str(error)}
    if not appointment:
        return {"error": "Appointment not found."}

    return {
        "message": "Appointment cancelled. The time is available again.",
        "appointment_id": appointment.id,
        "status": appointment.status.value,
    }


def reschedule_appointment(appointment_id: int, preferred_date_time: str):
    """Atomically move an appointment to a new available time."""
    try:
        appointment = db_manager.reschedule_appointment(
            appointment_id, preferred_date_time
        )
    except (InvalidAppointmentTransitionError, SlotUnavailableError) as error:
        return {"error": str(error)}
    if not appointment:
        return {"error": "Appointment not found."}

    return {
        "message": "Appointment rescheduled. Please confirm the new time.",
        "appointment_id": appointment.id,
        "status": appointment.status.value,
        "preferred_date_time": appointment.preferred_date_time.isoformat(),
    }

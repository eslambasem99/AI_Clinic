from datetime import datetime
import json

from fastapi import APIRouter, HTTPException
from services.agents import MultiAgent
from services.database import db_manager
from services.database.clinic_poc_db import (
    InvalidAppointmentTransitionError,
    SlotUnavailableError,
)
 
main = APIRouter(
    prefix="/api/v1",
    tags=["message"],
)
 
multi_agent = MultiAgent()


def _parse_interaction_ids(value: str | None) -> dict | None:
    """Parse the UI's named Gemini interaction IDs safely."""
    if value is None:
        return None
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise HTTPException(
            status_code=422,
            detail="interaction_ids must be a JSON object.",
        ) from error
    if not isinstance(parsed, dict):
        raise HTTPException(
            status_code=422,
            detail="interaction_ids must be a JSON object.",
        )
    return parsed


@main.post("/send_message")
def send_message(
    message: str,
    interaction_id: str | None = None,
    interaction_ids: str | None = None,
):
    response, next_interaction_id, next_interaction_ids = multi_agent.handle_query(
        message,
        interaction_ids=_parse_interaction_ids(interaction_ids),
        previous_interaction_id=interaction_id,
    )
    return {
        "message": "Message sent successfully",
        "response": response,
        "interaction_id": next_interaction_id,
        "interaction_ids": next_interaction_ids,
    }


def _appointment_payload(appointment):
    return {
        "id": appointment.id,
        "status": appointment.status.value,
        "preferred_date_time": appointment.preferred_date_time.isoformat(),
    }


@main.post("/appointments/{appointment_id}/confirm")
def confirm_appointment(appointment_id: int):
    try:
        appointment = db_manager.confirm_appointment(appointment_id)
    except InvalidAppointmentTransitionError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    return _appointment_payload(appointment)


@main.post("/appointments/{appointment_id}/cancel")
def cancel_appointment(appointment_id: int):
    try:
        appointment = db_manager.cancel_appointment(appointment_id)
    except InvalidAppointmentTransitionError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    return _appointment_payload(appointment)


@main.post("/appointments/{appointment_id}/reschedule")
def reschedule_appointment(appointment_id: int, preferred_date_time: str):
    try:
        appointment = db_manager.reschedule_appointment(
            appointment_id, datetime.fromisoformat(preferred_date_time.replace("Z", "+00:00"))
        )
    except (InvalidAppointmentTransitionError, SlotUnavailableError, ValueError) as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    return _appointment_payload(appointment)


@main.get("/outbox/due")
def list_due_outbox_messages():
    messages = db_manager.list_due_outbox_messages()
    return {
        "messages": [
            {
                "id": message.id,
                "appointment_id": message.appointment_id,
                "type": message.message_type.value,
                "body": message.body,
                "scheduled_for": message.scheduled_for.isoformat(),
            }
            for message in messages
        ]
    }


@main.post("/outbox/{message_id}/sent")
def mark_outbox_message_sent(message_id: int):
    message = db_manager.mark_outbox_message_sent(message_id)
    if not message:
        raise HTTPException(status_code=404, detail="Queued outbox message not found.")
    return {"id": message.id, "status": message.status.value}

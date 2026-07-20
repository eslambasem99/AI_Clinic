from .tools import (
    book_appointment,
    cancel_appointment,
    check_available_slots,
    confirm_appointment,
    is_slot_available,
    reschedule_appointment,
)
from .prompts import build_booking_system_prompt


check_available_slots_declaration = {
    "type": "function",
    "name": "check_available_slots",
    "description": "Checks available booking slots for one explicit clinic date.",
    "parameters": {
        "type": "object",
        "properties": {
            "day": {
                "type": "string",
                "description": (
                    "The date to check in YYYY-MM-DD format only, for example "
                    "2026-07-22. Resolve natural-language dates before calling."
                ),
            },
        },
        "required": ["day"],
    },
}

is_slot_available_declaration = {
    "type": "function",
    "name": "is_slot_available",
    "description": (
        "Checks whether one exact appointment time is available. "
        "Returns true or false only."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "datetime": {
                "type": "string",
                "description": (
                    "The requested appointment date and time in ISO-8601 format "
                    "only, for example 2026-07-22 14:00. Resolve natural-language "
                    "dates before calling."
                ),
            },
        },
        "required": ["datetime"],
    },
}

book_appointment_declaration = {
    "type": "function",
    "name": "book_appointment",
    "description": "Books an appointment for a patient.",
    "parameters": {
        "type": "object",
        "properties": {
            "patient_name": {
                "type": "string",
                "description": "The name of the patient.",
            },
            "phone_number": {
                "type": "string",
                "description": "The patient's contact phone number.",
            },
            "visit_type": {
                "type": "string",
                "description": "The type of visit (e.g., consultation, follow-up).",
            },
            "preferred_date_time": {
                "type": "string",
                "description": (
                    "The preferred appointment date and time in ISO-8601 format "
                    "only, for example 2026-07-22 14:00."
                ),
            },
        },
        "required": [
            "patient_name",
            "phone_number",
            "visit_type",
            "preferred_date_time",
        ],
    },
}

confirm_appointment_declaration = {
    "type": "function",
    "name": "confirm_appointment",
    "description": "Confirms an appointment using its booking ID.",
    "parameters": {
        "type": "object",
        "properties": {
            "appointment_id": {
                "type": "integer",
                "description": "The appointment ID returned when the booking was created.",
            },
        },
        "required": ["appointment_id"],
    },
}

cancel_appointment_declaration = {
    "type": "function",
    "name": "cancel_appointment",
    "description": "Cancels an appointment and releases its time slot.",
    "parameters": {
        "type": "object",
        "properties": {
            "appointment_id": {
                "type": "integer",
                "description": "The appointment ID returned when the booking was created.",
            },
        },
        "required": ["appointment_id"],
    },
}

reschedule_appointment_declaration = {
    "type": "function",
    "name": "reschedule_appointment",
    "description": "Moves an appointment to one new available date and time.",
    "parameters": {
        "type": "object",
        "properties": {
            "appointment_id": {
                "type": "integer",
                "description": "The appointment ID returned when the booking was created.",
            },
            "preferred_date_time": {
                "type": "string",
                "description": (
                    "The new appointment date and time in ISO-8601 format only."
                ),
            },
        },
        "required": ["appointment_id", "preferred_date_time"],
    },
}


BOOKING_TOOLS = [
    is_slot_available_declaration,
    check_available_slots_declaration,
    book_appointment_declaration,
    confirm_appointment_declaration,
    cancel_appointment_declaration,
    reschedule_appointment_declaration,
]


class BookingAgent:
    def __init__(self, llm_client):
        self.llm_client = llm_client

    def handle_query(self, user_query, previous_interaction_id=None):
        system_instruction = build_booking_system_prompt()
        interaction = self.llm_client.create_interaction(
            system_instruction=system_instruction,
            input=user_query,
            tools=BOOKING_TOOLS,
            previous_interaction_id=previous_interaction_id,
        )

        for _ in range(4):
            fc_step = self._extract_function_call(interaction)
            if not fc_step:
                return interaction.output_text, interaction.id
            interaction = self._handle_function_call(
                fc_step, interaction, system_instruction
            )

        raise RuntimeError("Booking agent exceeded the maximum tool-call rounds.")

    @staticmethod
    def _extract_function_call(interaction):
        return next((s for s in interaction.steps if s.type == "function_call"), None)

    def _handle_function_call(self, fc_step, interaction, system_instruction):
        if fc_step.name == "is_slot_available":
            result = is_slot_available(**fc_step.arguments)
        elif fc_step.name == "check_available_slots":
            result = check_available_slots(**fc_step.arguments)
        elif fc_step.name == "book_appointment":
            result = book_appointment(**fc_step.arguments)
        elif fc_step.name == "confirm_appointment":
            result = confirm_appointment(**fc_step.arguments)
        elif fc_step.name == "cancel_appointment":
            result = cancel_appointment(**fc_step.arguments)
        elif fc_step.name == "reschedule_appointment":
            result = reschedule_appointment(**fc_step.arguments)
        else:
            raise ValueError(f"Unknown function call: {fc_step.name}")

        final_interaction = self.llm_client.send_function_result(
            system_instruction=system_instruction,
            name=fc_step.name,
            call_id=fc_step.id,
            result=result,
            tools=BOOKING_TOOLS,
            previous_interaction_id=interaction.id,
        )
        return final_interaction

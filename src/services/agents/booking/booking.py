from .tools import check_available_slots, book_appointment
from .prompts import BOOKING_SYSTEM_PROMPT


check_available_slots_declaration = {
    "type": "function",
    "name": "check_available_slots",
    "description": "Checks for available booking slots.",
    "parameters": {
        "type": "object",
        "properties": {
            "day": {
                "type": "string",
                "description": "The day to check for available slots.",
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
                    "The requested appointment date and time in ISO-8601 format, "
                    "for example 2026-07-22 14:00."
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
                "description": "The phone number of the patient.",
            },
            "visit_type": {
                "type": "string",
                "description": "The type of visit (e.g., consultation, follow-up).",
            },
            "preferred_date_time": {
                "type": "string",
                "description": "The preferred date and time for the appointment.",
            },
            "first_visit_or_follow_up": {
                "type": "string",
                "description": "Indicates if this is a first visit or a follow-up.",
            },
            "category": {
                "type": "string",
                "description": (
                    "The category of the visit (e.g., pregnancy follow-up, gynecology consultation, "
                    "procedure follow-up, or other)."
                ),
            },
            "important_note": {
                "type": "string",
                "description": (
                    "Any important note for the reception team regarding the appointment."
                ),
            },
        },
        "required": [
            "patient_name",
            "phone_number",
            "visit_type",
            "preferred_date_time",
            "first_visit_or_follow_up",
            "category",
        ],
    },
}

BOOKING_TOOLS = [check_available_slots_declaration, book_appointment_declaration]


class BookingAgent:
    def __init__(self, llm_client):
        self.llm_client = llm_client

    def handle_query(self, user_query, previous_interaction_id=None):
        interaction = self.llm_client.create_interaction(
            system_instruction=BOOKING_SYSTEM_PROMPT,
            input=user_query,
            tools=BOOKING_TOOLS,
            previous_interaction_id=previous_interaction_id,
        )

        fc_step = self._extract_function_call(interaction)
        if fc_step:
            return self._handle_function_call(fc_step, interaction)

        return interaction.output_text, interaction.id

    @staticmethod
    def _extract_function_call(interaction):
        return next((s for s in interaction.steps if s.type == "function_call"), None)

    def _handle_function_call(self, fc_step, interaction):
        if fc_step.name == "check_available_slots":
            result = check_available_slots(**fc_step.arguments)
        elif fc_step.name == "book_appointment":
            result = book_appointment(**fc_step.arguments)
        else:
            raise ValueError(f"Unknown function call: {fc_step.name}")

        final_interaction = self.llm_client.send_function_result(
            system_instruction=BOOKING_SYSTEM_PROMPT,
            name=fc_step.name,
            call_id=fc_step.id,
            result=result,
            tools=BOOKING_TOOLS,
            previous_interaction_id=interaction.id,
        )
        return final_interaction.output_text, final_interaction.id
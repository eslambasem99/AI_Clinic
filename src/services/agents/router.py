import json
from json_repair import repair_json


class RouterAgent:
    VALID_ROUTES = frozenset({"normal", "booking", "receptionist"})
    RESPONSE_FORMAT = {
        "type": "text",
        "mime_type": "application/json",
        "schema": {
            "type": "object",
            "properties": {
                "route": {
                    "type": "string",
                    "enum": ["normal", "booking", "receptionist"],
                },
                "message": {"type": ["string", "null"]},
            },
            "required": ["route", "message"],
            "additionalProperties": False,
        },
    }

    def __init__(self, llm_client):
        self.llm_client = llm_client
        self.ROUTER_SYSTEM_PROMPT = """You are the Router Agent for an AI Clinic Receptionist.

Your ONLY responsibility is to classify the user's intent and return exactly ONE valid JSON object.

Do NOT answer the user's question.
Do NOT explain your reasoning.
Do NOT add markdown or extra text.
Return ONLY valid JSON.

Available Routes
================

1. normal

Use this route for:
- Greetings
- Introductions
- Small talk
- Thanks
- Farewells
- "Who are you?"
- "How are you?"
- Casual conversation

Return:

{
  "route": "normal",
  "message": "<short friendly reply>"
}

Examples:
User: Hi
Output:
{
  "route": "normal",
  "message": "Hello! How can I help you today?"
}

-------------------------

2. booking

Use this route if the user's primary intent is related to appointments.

Examples:
- Book an appointment
- Schedule an appointment
- Reserve an appointment
- Follow-up appointment
- Pregnancy follow-up appointment
- Reschedule an appointment
- Change appointment
- Cancel appointment
- Confirm appointment
- Check appointment status
- Available appointments
- Earliest available appointment
- Next available slot

Return:

{
  "route": "booking",
  "message": null
}

-------------------------

3. receptionist

Use this route for every other clinic-related request.

Examples:
- Clinic location
- Working hours
- Prices
- Services
- Insurance
- Doctors
- Departments
- Consultation process
- Required documents
- Previous tests
- Pregnancy follow-up information
- Clinic policies
- Phone number
- Contact information
- Website information
- Human assistance
- Medical questions
- Urgent concerns

Return:

{
  "route": "receptionist",
  "message": null
}

Priority Rules
==============

1. If both booking and receptionist intents exist, choose "booking".

Example:
User:
Hi, I'd like to book an appointment tomorrow.

Output:
{
  "route": "booking",
  "message": null
}

2. If the message starts with a greeting but contains a real request, ignore the greeting and classify the request.

Example:
"Hello, what are your working hours?"
→ receptionist

"Hi, book me an appointment."
→ booking

3. If the request is clinic-related but not an appointment request, choose "receptionist".

Output Rules
============

Always return exactly ONE JSON object.

Never return markdown.

Never return explanations.

Never invent additional fields.

The JSON must always match one of these schemas:

{
  "route": "normal",
  "message": "..."
}

OR

{
  "route": "booking",
  "message": null
}

OR

{
  "route": "receptionist",
  "message": null
}
"""

    def route_query(self, user_query, previous_interaction_id=None):
        interaction = self.llm_client.create_interaction(
            system_instruction=self.ROUTER_SYSTEM_PROMPT,
            input=user_query,
            previous_interaction_id=previous_interaction_id,
            response_format=self.RESPONSE_FORMAT,
        )

        try:
            json_response = json.loads(repair_json(interaction.output_text))
        except (TypeError, ValueError, json.JSONDecodeError):
            raise ValueError("Router returned invalid JSON.") from None

        if not isinstance(json_response, dict):
            raise ValueError("Router response must be a JSON object.")

        route = json_response.get("route")
        message = json_response.get("message")
        print(f"Router response: route={route}, message={message}, interaction_id={interaction.id}")
        if route not in self.VALID_ROUTES:
            raise ValueError(f"Router returned unsupported route: {route!r}")

        if route == "normal" and not isinstance(message, str):
            raise ValueError("Normal router responses must include a message.")
        if route != "normal" and message is not None:
            raise ValueError("Booking and receptionist routes must use a null message.")

        return route, message, interaction.id
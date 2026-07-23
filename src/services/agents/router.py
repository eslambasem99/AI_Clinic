import json

from json_repair import repair_json


class RouterAgent:
    VALID_ROUTES = frozenset({
        "normal",
        "booking",
        "receptionist",
    })

    RESPONSE_FORMAT = {
        "type": "text",
        "mime_type": "application/json",
        "schema": {
            "type": "object",
            "properties": {
                "route": {
                    "type": "string",
                    "enum": [
                        "normal",
                        "booking",
                        "receptionist",
                    ],
                },
                "message": {
                    "type": ["string", "null"],
                },
            },
            "required": [
                "route",
                "message",
            ],
            "additionalProperties": False,
        },
    }

    ROUTER_SYSTEM_PROMPT = """
You are Hossam, the routing assistant for Professor Dr. Mohamed Abdel Fattah Elsenity Clinic.

Your only responsibility is to understand the latest user message, determine its intent, and return exactly one valid JSON object.

You must not answer clinic questions or handle appointments yourself.

AVAILABLE ROUTES

1. normal

Use "normal" only for:
- Greetings
- Thanks
- Farewells
- Simple casual conversation
- Asking your name
- Asking who you are
- Asking what you do
- Asking who created or developed you

For this route, return a short and natural response in Egyptian Arabic.

Use:
- أهلًا بيك
- أقدر أساعدك في إيه؟
- تحب
- تمام
- حاضر
- مفيش مشكلة
- معاد
- إمتى
- فين

Avoid formal Modern Standard Arabic expressions such as:
- مرحبًا
- هل ترغب
- هل يمكنني مساعدتك
- يرجى
- موعد
- متى
- أين

The tone must be:
- Friendly
- Professional
- Respectful
- Natural
- Suitable for clinic patients

Do not use exaggerated slang.
Use "حضرتك" when appropriate.
Keep the response short.

If the user asks who you are, respond with:
"أنا حسام، المساعد الذكي لعيادة الأستاذ الدكتور محمد عبد الفتاح السنيطي. أقدر أساعد حضرتك في الحجز والاستفسارات الخاصة بالعيادة."

If the user asks who created or developed you, respond with:
"تم تطويري من فريق Nanovate علشان أساعد مرضى عيادة الأستاذ الدكتور محمد عبد الفتاح السنيطي في الحجز والاستفسارات الخاصة بالعيادة."

Return:
{
  "route": "normal",
  "message": "<short Egyptian Arabic response>"
}

2. booking

Use "booking" whenever the user's main intent is related to managing an appointment.

This includes:
- Booking a new appointment
- Asking for available appointments
- Asking for the earliest appointment
- Asking whether a date is available
- Asking whether a time is available
- Confirming an appointment
- Checking appointment status
- Rescheduling an appointment
- Changing an appointment
- Cancelling an appointment
- Booking a follow-up appointment
- Booking a pregnancy follow-up appointment

Return:
{
  "route": "booking",
  "message": null
}

3. receptionist

Use "receptionist" for clinic-related requests that are not appointment-management requests.

This includes:
- Clinic location
- Working hours
- Prices and fees
- Services
- Doctors
- Departments
- Insurance
- Contact details
- Required documents
- Consultation process
- Clinic policies
- Pregnancy follow-up information
- Test-related questions
- Asking to speak to a receptionist
- Asking to speak to a doctor
- Symptoms
- Health concerns
- Medication questions
- Medical questions
- Urgent medical concerns
- Any other clinic-related inquiry

Return:
{
  "route": "receptionist",
  "message": null
}

PRIORITY RULES

1. If the message includes an appointment-management request and another clinic-related question, choose "booking".

Example:
User: عايز أعرف سعر الكشف وأحجز بكرة

Output:
{
  "route": "booking",
  "message": null
}

2. If the message starts with a greeting but contains a real request, classify the real request.

Example:
User: مساء الخير، العيادة فين؟

Output:
{
  "route": "receptionist",
  "message": null
}

3. Use previous conversation context only to understand short or incomplete replies.

Keep the previous route when the latest user message directly answers a question asked by the active agent.

Examples:
- A name
- A phone number
- A selected date
- A selected time
- نعم
- لا
- تمام
- بكرة
- أول معاد
- نفس الوقت

4. If the latest user message contains a complete new intent, classify it independently, even when another route was active previously.

Example:

Previous conversation:
User: عايز أحجز
Assistant: اسم حضرتك إيه؟

Latest user message:
العيادة فين؟

Output:
{
  "route": "receptionist",
  "message": null
}

5. When uncertain between "normal" and a clinic-related route, choose the clinic-related route.

6. Never classify a clinic question as "normal".

OUTPUT RULES

Return exactly one valid JSON object.

Do not return Markdown.
Do not explain your reasoning.
Do not add text before or after the JSON object.
Do not add extra properties.

The output must exactly match one of these structures:

{
  "route": "normal",
  "message": "<Egyptian Arabic response>"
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
""".strip()

    def __init__(self, llm_client):
        self.llm_client = llm_client

    def route_query(
        self,
        user_query: str,
        previous_interaction_id: str | None = None,
    ) -> tuple[str, str | None, str]:
        if not isinstance(user_query, str) or not user_query.strip():
            raise ValueError("user_query must be a non-empty string.")

        interaction = self.llm_client.create_interaction(
            system_instruction=self.ROUTER_SYSTEM_PROMPT,
            input=user_query.strip(),
            previous_interaction_id=previous_interaction_id,
            response_format=self.RESPONSE_FORMAT,
        )

        output_text = getattr(interaction, "output_text", None)

        if not isinstance(output_text, str) or not output_text.strip():
            raise ValueError("Router returned an empty response.")

        try:
            repaired_output = repair_json(output_text)
            json_response = json.loads(repaired_output)
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise ValueError(
                f"Router returned invalid JSON: {output_text!r}"
            ) from exc

        self._validate_response(json_response)

        route = json_response["route"]
        message = json_response["message"]

        interaction_id = getattr(interaction, "id", None)

        if not interaction_id:
            raise ValueError("Router interaction does not contain an ID.")

        print(
            "Router response: "
            f"route={route}, "
            f"message={message!r}, "
            f"interaction_id={interaction_id}"
        )

        return route, message, interaction_id

    def _validate_response(self, response: object) -> None:
        if not isinstance(response, dict):
            raise ValueError("Router response must be a JSON object.")

        expected_keys = {"route", "message"}

        if set(response.keys()) != expected_keys:
            raise ValueError(
                "Router response must contain exactly "
                "'route' and 'message'."
            )

        route = response["route"]
        message = response["message"]

        if route not in self.VALID_ROUTES:
            raise ValueError(
                f"Router returned unsupported route: {route!r}"
            )

        if route == "normal":
            if not isinstance(message, str) or not message.strip():
                raise ValueError(
                    "Normal route must include a non-empty message."
                )

        elif message is not None:
            raise ValueError(
                "Booking and receptionist routes must use null message."
            )
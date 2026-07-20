import json
import os
from google import genai


class LLMClient:
    def __init__(self, model="gemini-3.1-flash-lite"):
        api_key = os.environ["GEMINI_API_KEY"]  # set this in your environment, don't hardcode it

        self.client = genai.Client(api_key=api_key)
        self.model = model

    def create_interaction(
        self,
        system_instruction,
        input,
        tools=None,
        previous_interaction_id=None,
        response_format=None,
    ):
        """Start or continue an interaction. Returns the raw interaction object
        so callers can inspect interaction.steps for function calls, or read
        interaction.output_text / interaction.id directly."""
        kwargs = {
            "model": self.model,
            "input": input,
            "system_instruction": system_instruction,
        }
        if tools:
            kwargs["tools"] = tools
        if previous_interaction_id:
            kwargs["previous_interaction_id"] = previous_interaction_id
        if response_format:
            kwargs["response_format"] = response_format

        return self.client.interactions.create(**kwargs)

    def send_function_result(
        self,
        system_instruction,
        name,
        call_id,
        result,
        tools,
        previous_interaction_id,
    ):
        """Send a function's execution result back and continue the same
        interaction chain via previous_interaction_id."""
        return self.client.interactions.create(
            model=self.model,
            system_instruction=system_instruction,
            input=[
                {
                    "type": "function_result",
                    "name": name,
                    "call_id": call_id,
                    "result": [{"type": "text", "text": json.dumps(result)}],
                }
            ],
            tools=tools,
            previous_interaction_id=previous_interaction_id,
        )
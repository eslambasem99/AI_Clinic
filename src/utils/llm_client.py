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
            # An interaction ID can only be resumed later when it is stored.
            "store": True,
        }
        if tools:
            kwargs["tools"] = tools
        if previous_interaction_id:
            kwargs["previous_interaction_id"] = previous_interaction_id
        if response_format:
            kwargs["response_format"] = response_format

        try:
            return self.client.interactions.create(**kwargs)
        except Exception as error:
            # A browser can retain an expired Gemini interaction ID. Starting a
            # fresh turn is safer than returning a 500; the caller replaces only
            # the affected agent's ID with the new interaction ID.
            if previous_interaction_id and self._is_not_found_error(error):
                retry_kwargs = dict(kwargs)
                retry_kwargs.pop("previous_interaction_id", None)
                return self.client.interactions.create(**retry_kwargs)
            raise

    @staticmethod
    def _is_not_found_error(error: Exception) -> bool:
        status_code = getattr(error, "status_code", None)
        if status_code is None:
            status_code = getattr(error, "code", None)
        return status_code == 404 or "Error code: 404" in str(error)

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
            store=True,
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

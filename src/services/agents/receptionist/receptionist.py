from .prompts import RECEPTIONIST_SYSTEM_PROMPT
from .tools import search_knowledge_base


search_knowledge_base_declaration = {
    "type": "function",
    "name": "search_knowledge_base",
    "description": "Searches the clinic knowledge base for relevant information based on the provided query.",
    "parameters": {
        "type": "object",
        "properties": {
            "search_query": {
                "type": "string",
                "description": (
                    "The search query used to find relevant information in the knowledge base. "
                    "Write a concise query containing the main topic, keywords, or user intent. "
                    "Example: 'clinic working hours', 'appointment cancellation policy', "
                    "'employee annual leave rules'."
                ),
            },
        },
        "required": ["search_query"],
    },
}

RECEPTIONIST_TOOLS = [search_knowledge_base_declaration]


class ReceptionistAgent:
    def __init__(self, llm_client):
        self.llm_client = llm_client

    def handle_query(self, user_query, previous_interaction_id=None):
        interaction = self.llm_client.create_interaction(
            system_instruction=RECEPTIONIST_SYSTEM_PROMPT,
            input=user_query,
            tools=RECEPTIONIST_TOOLS,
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
        if fc_step.name == "search_knowledge_base":
            result = search_knowledge_base(fc_step.arguments.get("search_query"))
            print(f"Function call result: {result}")
        else:
            raise ValueError(f"Unknown function call: {fc_step.name}")

        final_interaction = self.llm_client.send_function_result(
            system_instruction=RECEPTIONIST_SYSTEM_PROMPT,
            name=fc_step.name,
            call_id=fc_step.id,
            result=result,
            tools=RECEPTIONIST_TOOLS,
            previous_interaction_id=interaction.id,
        )
        print(f"Final interaction: {final_interaction}")
        return final_interaction.output_text, final_interaction.id

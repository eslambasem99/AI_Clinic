from .router import RouterAgent
from .receptionist.receptionist import ReceptionistAgent
from .booking.booking import BookingAgent
from utils.llm_client import LLMClient


class MultiAgent:
    INTERACTION_ROLES = ("router", "booking", "receptionist")

    def __init__(self):
        self.llm_client = LLMClient()
        self.router_agent = RouterAgent(self.llm_client)
        self.receptionist_agent = ReceptionistAgent(self.llm_client)
        self.booking_agent = BookingAgent(self.llm_client)

    @classmethod
    def _normalise_interaction_ids(cls, interaction_ids):
        """Keep each Gemini conversation attached to the agent that created it."""
        normalised = {role: None for role in cls.INTERACTION_ROLES}
        if not isinstance(interaction_ids, dict):
            return normalised

        for role in cls.INTERACTION_ROLES:
            interaction_id = interaction_ids.get(role)
            if isinstance(interaction_id, str) and interaction_id.strip():
                normalised[role] = interaction_id
        return normalised

    def handle_query(
        self,
        user_query,
        interaction_ids=None,
        previous_interaction_id=None,
    ):
        """Route a message while preserving independent Gemini histories.

        ``previous_interaction_id`` remains supported for callers using the
        former scalar API. It is deliberately never sent to the router,
        because it may have been created by a specialist agent.
        """
        session_interaction_ids = self._normalise_interaction_ids(interaction_ids)
        route, message, router_interaction_id = self.router_agent.route_query(
            user_query,
            previous_interaction_id=session_interaction_ids["router"],
        )
        session_interaction_ids["router"] = router_interaction_id

        if route == "receptionist":
            response, next_interaction_id = self.receptionist_agent.handle_query(
                user_query,
                previous_interaction_id=(
                    session_interaction_ids["receptionist"]
                    or previous_interaction_id
                ),
            )
            session_interaction_ids["receptionist"] = next_interaction_id
            return response, next_interaction_id, session_interaction_ids
        if route == "booking":
            response, next_interaction_id = self.booking_agent.handle_query(
                user_query,
                previous_interaction_id=(
                    session_interaction_ids["booking"] or previous_interaction_id
                ),
            )
            session_interaction_ids["booking"] = next_interaction_id
            return response, next_interaction_id, session_interaction_ids
        if route == "normal":
            return message, router_interaction_id, session_interaction_ids

        raise ValueError(f"Unknown route: {route}")

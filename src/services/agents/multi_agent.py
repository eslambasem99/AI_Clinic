from .router import RouterAgent
from .receptionist.receptionist import ReceptionistAgent
from .booking.booking import BookingAgent
from utils.llm_client import LLMClient


class MultiAgent:
    def __init__(self):
        self.llm_client = LLMClient()
        self.router_agent = RouterAgent(self.llm_client)
        self.receptionist_agent = ReceptionistAgent(self.llm_client)
        self.booking_agent = BookingAgent(self.llm_client)

    def handle_query(self, user_query, previous_interaction_id=None):
        route, message, router_interaction_id = self.router_agent.route_query(
            user_query, previous_interaction_id=previous_interaction_id
        )

        if route == "receptionist":
            return self.receptionist_agent.handle_query(user_query, previous_interaction_id)
        if route == "booking":
            return self.booking_agent.handle_query(user_query, previous_interaction_id)
        if route == "normal":
            return message, router_interaction_id

        raise ValueError(f"Unknown route: {route}")
from fastapi import APIRouter
from services.agents import MultiAgent
 
main = APIRouter(
    prefix="/api/v1",
    tags=["message"],
)
 
multi_agent = MultiAgent()
 
 
@main.post("/send_message")
def send_message(message: str, interaction_id: str | None = None):
    response, next_interaction_id = multi_agent.handle_query(
        message,
        previous_interaction_id=interaction_id,
    )
    return {
        "message": "Message sent successfully",
        "response": response,
        "interaction_id": next_interaction_id,
    }
from pydantic import BaseModel, ConfigDict


class ConversationTurnResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    call_id: int
    language: str | None
    state: str
    current_step: str
    agent_response: str
    ticket_id: int | None = None
    escalation_detected: bool = False

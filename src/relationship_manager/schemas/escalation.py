from pydantic import BaseModel


class EscalationCreate(BaseModel):
    reason: str

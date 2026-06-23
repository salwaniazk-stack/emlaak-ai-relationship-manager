from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TicketCreate(BaseModel):
    subject: str = Field(..., min_length=3, max_length=255)
    description: str = Field(..., min_length=5)
    priority: Literal["low", "normal", "high", "urgent"] = "normal"
    investor_id: int | None = None
    call_id: int | None = None


class TicketRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject: str
    description: str
    status: str
    priority: str
    investor_id: int | None
    call_id: int | None
    created_at: datetime
    updated_at: datetime

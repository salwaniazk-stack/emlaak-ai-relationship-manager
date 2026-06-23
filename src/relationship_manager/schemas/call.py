from pydantic import BaseModel


class CallRead(BaseModel):
    id: int
    state: str

from pydantic import BaseModel


class InvestorRead(BaseModel):
    id: int

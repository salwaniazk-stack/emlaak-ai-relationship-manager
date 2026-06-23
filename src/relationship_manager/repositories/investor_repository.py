from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from relationship_manager.models.investor import Investor


class InvestorRepository:
    """Database operations for investors."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def find_by_cnic_and_date_of_birth(self, cnic: str, date_of_birth: date) -> list[Investor]:
        statement = select(Investor).where(
            Investor.cnic == cnic,
            Investor.date_of_birth == date_of_birth,
            Investor.status == "active",
        )
        return list(self.db.execute(statement).scalars().all())

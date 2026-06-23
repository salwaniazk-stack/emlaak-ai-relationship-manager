from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from relationship_manager.models.call import Call


class CallRepository:
    """Database operations for call sessions."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_inbound(self) -> Call:
        call = Call(direction="inbound", state="active", current_step="awaiting_language")
        self.db.add(call)

        try:
            self.db.commit()
            self.db.refresh(call)
        except SQLAlchemyError:
            self.db.rollback()
            raise

        return call

    def get_by_id(self, call_id: int) -> Call | None:
        statement = select(Call).where(Call.id == call_id)
        return self.db.execute(statement).scalar_one_or_none()

    def save(self, call: Call) -> Call:
        try:
            self.db.add(call)
            self.db.commit()
            self.db.refresh(call)
        except SQLAlchemyError:
            self.db.rollback()
            raise

        return call

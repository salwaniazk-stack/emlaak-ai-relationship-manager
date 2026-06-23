from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from relationship_manager.models.ticket import Ticket
from relationship_manager.schemas.ticket import TicketCreate


class TicketRepository:
    """Database operations for support tickets."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, ticket_in: TicketCreate) -> Ticket:
        ticket = Ticket(**ticket_in.model_dump())
        self.db.add(ticket)

        try:
            self.db.commit()
            self.db.refresh(ticket)
        except SQLAlchemyError:
            self.db.rollback()
            raise

        return ticket

    def get_by_id(self, ticket_id: int) -> Ticket | None:
        statement = select(Ticket).where(Ticket.id == ticket_id)
        return self.db.execute(statement).scalar_one_or_none()

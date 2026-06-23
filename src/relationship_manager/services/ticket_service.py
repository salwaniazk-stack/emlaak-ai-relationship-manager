from sqlalchemy.exc import SQLAlchemyError

from relationship_manager.core.exceptions import RelationshipManagerError
from relationship_manager.models.ticket import Ticket
from relationship_manager.repositories.ticket_repository import TicketRepository
from relationship_manager.schemas.ticket import TicketCreate


class TicketNotFoundError(RelationshipManagerError):
    """Raised when a ticket cannot be found."""


class TicketPersistenceError(RelationshipManagerError):
    """Raised when ticket persistence fails."""


class TicketService:
    """Creates and updates support tickets."""

    def __init__(self, repository: TicketRepository) -> None:
        self.repository = repository

    def create_ticket(self, ticket_in: TicketCreate) -> Ticket:
        try:
            return self.repository.create(ticket_in)
        except SQLAlchemyError as exc:
            raise TicketPersistenceError("Could not create ticket.") from exc

    def get_ticket(self, ticket_id: int) -> Ticket:
        try:
            ticket = self.repository.get_by_id(ticket_id)
        except SQLAlchemyError as exc:
            raise TicketPersistenceError("Could not retrieve ticket.") from exc

        if ticket is None:
            raise TicketNotFoundError(f"Ticket {ticket_id} was not found.")

        return ticket

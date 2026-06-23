from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from relationship_manager.api.deps import get_db
from relationship_manager.repositories.ticket_repository import TicketRepository
from relationship_manager.schemas.ticket import TicketCreate, TicketRead
from relationship_manager.services.ticket_service import (
    TicketNotFoundError,
    TicketPersistenceError,
    TicketService,
)

router = APIRouter()


def get_ticket_service(db: Session = Depends(get_db)) -> TicketService:
    return TicketService(TicketRepository(db))


@router.post("", response_model=TicketRead, status_code=status.HTTP_201_CREATED)
def create_ticket(
    ticket_in: TicketCreate,
    service: TicketService = Depends(get_ticket_service),
) -> TicketRead:
    try:
        return service.create_ticket(ticket_in)
    except TicketPersistenceError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create ticket.",
        ) from exc


@router.get("/{ticket_id}", response_model=TicketRead)
def get_ticket(
    ticket_id: int,
    service: TicketService = Depends(get_ticket_service),
) -> TicketRead:
    try:
        return service.get_ticket(ticket_id)
    except TicketNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.") from exc
    except TicketPersistenceError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve ticket.",
        ) from exc

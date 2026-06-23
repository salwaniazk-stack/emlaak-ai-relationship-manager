import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from relationship_manager.db.base import Base, import_models
from relationship_manager.repositories.call_repository import CallRepository
from relationship_manager.repositories.ticket_repository import TicketRepository
from relationship_manager.services.conversation_service import ConversationService
from relationship_manager.services.ticket_service import TicketService


@pytest.fixture
def conversation_service():
    import_models()
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = testing_session()

    service = ConversationService(
        call_repository=CallRepository(db),
        ticket_service=TicketService(TicketRepository(db)),
    )

    try:
        yield service
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_language_selection_english(conversation_service):
    started = conversation_service.start_conversation()

    response = conversation_service.handle_message(started.call_id, "English")

    assert response.language == "en"
    assert response.current_step == "full_name"
    assert "full name" in response.agent_response.lower()


def test_language_selection_urdu(conversation_service):
    started = conversation_service.start_conversation()

    response = conversation_service.handle_message(started.call_id, "Urdu")

    assert response.language == "ur"
    assert response.current_step == "full_name"
    assert "مکمل نام" in response.agent_response


def test_missing_required_field_fallback(conversation_service):
    started = conversation_service.start_conversation()
    conversation_service.handle_message(started.call_id, "English")

    response = conversation_service.handle_message(started.call_id, "")

    assert response.current_step == "full_name"
    assert "did not understand" in response.agent_response.lower()
    assert "full name" in response.agent_response.lower()


def test_ticket_creation_after_all_fields_are_collected(conversation_service):
    started = conversation_service.start_conversation()
    conversation_service.handle_message(started.call_id, "English")
    conversation_service.handle_message(started.call_id, "Ayesha Khan")
    conversation_service.handle_message(started.call_id, "12345-1234567-1")
    conversation_service.handle_message(started.call_id, "FOL-1001")
    conversation_service.handle_message(started.call_id, "Income Fund")

    response = conversation_service.handle_message(
        started.call_id,
        "I need help because my account statement is missing.",
    )

    assert response.state == "completed"
    assert response.current_step == "ticket_created"
    assert response.ticket_id == 1
    assert "ticket number is 1" in response.agent_response.lower()


def test_escalation_detection(conversation_service):
    started = conversation_service.start_conversation()
    conversation_service.handle_message(started.call_id, "English")
    conversation_service.handle_message(started.call_id, "Ayesha Khan")
    conversation_service.handle_message(started.call_id, "1234512345671")
    conversation_service.handle_message(started.call_id, "FOL-1001")
    conversation_service.handle_message(started.call_id, "Income Fund")

    response = conversation_service.handle_message(
        started.call_id,
        "I am angry and want to speak to a human because this failed many times.",
    )

    assert response.escalation_detected is True
    assert response.ticket_id == 1
    assert response.state == "completed"

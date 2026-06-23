from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from relationship_manager.db.base import Base, import_models
from relationship_manager.models.investor import Investor
from relationship_manager.repositories.call_repository import CallRepository
from relationship_manager.repositories.investor_repository import InvestorRepository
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

    db.add_all(
        [
            Investor(
                full_name="Ayesha Khan",
                cnic="1234512345671",
                date_of_birth=date(1990, 1, 15),
                folio_number="FOL-1001",
                fund_name="Income Fund",
                phone_number="03001234567",
            ),
            Investor(
                full_name="Ayesha Khan",
                cnic="9999912345671",
                date_of_birth=date(1991, 2, 20),
                folio_number="FOL-2001",
                fund_name="Equity Fund",
                phone_number="03001112222",
            ),
            Investor(
                full_name="Ayesha Khan",
                cnic="9999912345671",
                date_of_birth=date(1991, 2, 20),
                folio_number="FOL-2002",
                fund_name="Money Market Fund",
                phone_number="03003334444",
            ),
        ]
    )
    db.commit()

    service = ConversationService(
        call_repository=CallRepository(db),
        investor_repository=InvestorRepository(db),
        ticket_service=TicketService(TicketRepository(db)),
    )

    try:
        yield service
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_new_opening_wording(conversation_service):
    response = conversation_service.start_conversation()

    assert "Assalam-o-Alaikum. Thank you for calling Emlaak Financials." in response.agent_response
    assert "For English, please say English." in response.agent_response
    assert "Urdu ke liye, barah-e-karam Urdu kahiye." in response.agent_response
    assert "Please choose your preferred language" not in response.agent_response


def test_language_selection_english_asks_for_cnic(conversation_service):
    started = conversation_service.start_conversation()

    response = conversation_service.handle_message(started.call_id, "English")

    assert response.language == "en"
    assert response.current_step == "cnic"
    assert "cnic" in response.agent_response.lower()


def test_language_selection_urdu_asks_for_cnic(conversation_service):
    started = conversation_service.start_conversation()

    response = conversation_service.handle_message(started.call_id, "Urdu")

    assert response.language == "ur"
    assert response.current_step == "cnic"
    assert "cnic" in response.agent_response.lower()


def test_missing_required_field_fallback(conversation_service):
    started = conversation_service.start_conversation()
    conversation_service.handle_message(started.call_id, "English")

    response = conversation_service.handle_message(started.call_id, "")

    assert response.current_step == "cnic"
    assert "did not catch that clearly" in response.agent_response.lower()
    assert "cnic" in response.agent_response.lower()


def test_issue_received_before_language_selection_in_urdu(conversation_service):
    started = conversation_service.start_conversation()

    response = conversation_service.handle_message(
        started.call_id,
        "Meri transaction paanch din se pending hai",
    )
    call = conversation_service.call_repository.get_by_id(started.call_id)

    assert response.language is None
    assert response.current_step == "awaiting_language"
    assert "Main aap ka masla note kar raha hoon" in response.agent_response
    assert call.collected_data["issue_description"] == "Meri transaction paanch din se pending hai"
    assert call.collected_data["inferred_language"] == "ur"
    assert call.collected_data["issue_received_before_language_selection"] is True


def test_issue_received_before_language_selection_in_english(conversation_service):
    started = conversation_service.start_conversation()

    response = conversation_service.handle_message(
        started.call_id,
        "My transaction has been pending for five days.",
    )
    call = conversation_service.call_repository.get_by_id(started.call_id)

    assert response.language is None
    assert response.current_step == "awaiting_language"
    assert "I have noted your issue" in response.agent_response
    assert call.collected_data["issue_description"] == "My transaction has been pending for five days."
    assert call.collected_data["inferred_language"] == "en"


def test_issue_is_preserved_after_language_selection(conversation_service):
    started = conversation_service.start_conversation()
    conversation_service.handle_message(
        started.call_id,
        "Meri transaction 5 din se pending hai.",
    )

    response = conversation_service.handle_message(started.call_id, "Urdu")
    call = conversation_service.call_repository.get_by_id(started.call_id)

    assert response.language == "ur"
    assert response.current_step == "cnic"
    assert call.collected_data["issue_description"] == "Meri transaction 5 din se pending hai."


def test_exact_client_lookup_uses_retrieved_details_and_confirms_contact(conversation_service):
    started = conversation_service.start_conversation()
    conversation_service.handle_message(started.call_id, "English")
    conversation_service.handle_message(started.call_id, "12345-1234567-1")

    response = conversation_service.handle_message(started.call_id, "1990-01-15")
    call = conversation_service.call_repository.get_by_id(started.call_id)

    assert response.current_step == "issue_description"
    assert "found your record under Ayesha Khan" in response.agent_response
    assert call.investor_id == 1
    assert call.collected_data["lookup_status"] == "exact_match"
    assert call.collected_data["full_name"] == "Ayesha Khan"
    assert call.collected_data["folio_number"] == "FOL-1001"
    assert call.collected_data["fund_name"] == "Income Fund"
    assert call.collected_data["retrieved_contact_number"] == "03001234567"
    assert "contact_number" not in call.collected_data


def test_exact_match_collects_contact_number_before_ticket_creation(conversation_service):
    started = conversation_service.start_conversation()
    conversation_service.handle_message(started.call_id, "English")
    conversation_service.handle_message(started.call_id, "1234512345671")
    conversation_service.handle_message(started.call_id, "1990-01-15")

    response = conversation_service.handle_message(
        started.call_id,
        "I need help because my account statement is missing.",
    )

    assert response.state == "active"
    assert response.current_step == "contact_number"
    assert response.ticket_id is None
    assert "contact number" in response.agent_response.lower()


def test_ticket_creation_after_exact_match_and_contact_confirmation(conversation_service):
    started = conversation_service.start_conversation()
    conversation_service.handle_message(started.call_id, "English")
    conversation_service.handle_message(started.call_id, "1234512345671")
    conversation_service.handle_message(started.call_id, "1990-01-15")
    conversation_service.handle_message(
        started.call_id,
        "I need help because my account statement is missing.",
    )

    response = conversation_service.handle_message(started.call_id, "0300-1234567")
    call = conversation_service.call_repository.get_by_id(started.call_id)

    assert response.state == "completed"
    assert response.current_step == "ticket_created"
    assert response.ticket_id == 1
    assert call.investor_id == 1
    assert call.collected_data["contact_number"] == "03001234567"


def test_no_client_lookup_match_falls_back_to_manual_collection_and_review(conversation_service):
    started = conversation_service.start_conversation()
    conversation_service.handle_message(started.call_id, "English")
    conversation_service.handle_message(started.call_id, "1111111111111")

    response = conversation_service.handle_message(started.call_id, "1985-05-20")
    call = conversation_service.call_repository.get_by_id(started.call_id)

    assert response.current_step == "full_name"
    assert response.escalation_detected is True
    assert "could not find an exact record" in response.agent_response.lower()
    assert call.collected_data["lookup_status"] == "no_match"
    assert call.collected_data["team_review_reason"] == "client_lookup_no_match"


def test_no_match_manual_flow_still_creates_ticket(conversation_service):
    started = conversation_service.start_conversation()
    conversation_service.handle_message(started.call_id, "English")
    conversation_service.handle_message(started.call_id, "1111111111111")
    conversation_service.handle_message(started.call_id, "1985-05-20")
    conversation_service.handle_message(started.call_id, "Sara Ahmed")
    conversation_service.handle_message(started.call_id, "FOL-9999")
    conversation_service.handle_message(started.call_id, "Income Fund")
    conversation_service.handle_message(
        started.call_id,
        "My transaction has been pending for five days.",
    )

    response = conversation_service.handle_message(started.call_id, "03111234567")
    call = conversation_service.call_repository.get_by_id(started.call_id)

    assert response.state == "completed"
    assert response.ticket_id == 1
    assert response.escalation_detected is True
    assert call.collected_data["lookup_status"] == "no_match"


def test_multiple_client_lookup_matches_asks_for_folio_or_fund(conversation_service):
    started = conversation_service.start_conversation()
    conversation_service.handle_message(started.call_id, "English")
    conversation_service.handle_message(started.call_id, "9999912345671")

    response = conversation_service.handle_message(started.call_id, "1991-02-20")
    call = conversation_service.call_repository.get_by_id(started.call_id)

    assert response.current_step == "disambiguation"
    assert "folio number or fund name" in response.agent_response.lower()
    assert call.collected_data["lookup_status"] == "multiple_matches"
    assert len(call.collected_data["candidate_investors"]) == 2


def test_multiple_match_can_be_resolved_by_folio(conversation_service):
    started = conversation_service.start_conversation()
    conversation_service.handle_message(started.call_id, "English")
    conversation_service.handle_message(started.call_id, "9999912345671")
    conversation_service.handle_message(started.call_id, "1991-02-20")

    response = conversation_service.handle_message(started.call_id, "FOL-2002")
    call = conversation_service.call_repository.get_by_id(started.call_id)

    assert response.current_step == "issue_description"
    assert call.investor_id == 3
    assert call.collected_data["lookup_status"] == "resolved_multiple_match"
    assert call.collected_data["fund_name"] == "Money Market Fund"


def test_angry_upset_wording_and_contact_number_collection(conversation_service):
    started = conversation_service.start_conversation()
    conversation_service.handle_message(started.call_id, "English")
    conversation_service.handle_message(started.call_id, "1234512345671")
    conversation_service.handle_message(started.call_id, "1990-01-15")

    response = conversation_service.handle_message(
        started.call_id,
        "I am angry because this transaction failed many times.",
    )

    assert response.escalation_detected is True
    assert response.current_step == "contact_number"
    assert response.ticket_id is None
    assert "I understand your concern and appreciate your patience" in response.agent_response
    assert "I am sorry this has been frustrating" not in response.agent_response
    assert "contact number" in response.agent_response.lower()


def test_escalation_detection_collects_contact_number_before_ending(conversation_service):
    started = conversation_service.start_conversation()
    conversation_service.handle_message(started.call_id, "English")
    conversation_service.handle_message(started.call_id, "1234512345671")
    conversation_service.handle_message(started.call_id, "1990-01-15")

    response = conversation_service.handle_message(
        started.call_id,
        "I want to speak to an agent because this failed many times.",
    )

    assert response.escalation_detected is True
    assert response.current_step == "contact_number"
    assert response.ticket_id is None
    assert "someone from our team will review this" in response.agent_response.lower()
    assert "contact number" in response.agent_response.lower()

    completed = conversation_service.handle_message(started.call_id, "03001234567")

    assert completed.escalation_detected is True
    assert completed.ticket_id == 1
    assert completed.state == "completed"


def test_urdu_completion_uses_team_follow_up_wording(conversation_service):
    started = conversation_service.start_conversation()
    conversation_service.handle_message(started.call_id, "Urdu")
    conversation_service.handle_message(started.call_id, "1234512345671")
    conversation_service.handle_message(started.call_id, "1990-01-15")
    conversation_service.handle_message(started.call_id, "Mera account statement nahi aa raha.")

    response = conversation_service.handle_message(started.call_id, "03001234567")

    assert response.ticket_id == 1
    assert response.state == "completed"
    assert "Hamari team" in response.agent_response

from collections.abc import Callable

from sqlalchemy.exc import SQLAlchemyError

from relationship_manager.core.exceptions import RelationshipManagerError
from relationship_manager.models.call import Call
from relationship_manager.repositories.call_repository import CallRepository
from relationship_manager.schemas.conversation import ConversationTurnResponse
from relationship_manager.schemas.ticket import TicketCreate
from relationship_manager.services.ticket_service import TicketPersistenceError, TicketService


class ConversationError(RelationshipManagerError):
    """Base exception for local conversation handling."""


class ConversationNotFoundError(ConversationError):
    """Raised when a call conversation cannot be found."""


class ConversationPersistenceError(ConversationError):
    """Raised when conversation state cannot be saved."""


class ConversationService:
    """Local Phase 1 inbound conversation flow for existing investor ticketing."""

    REQUIRED_FIELDS = (
        "full_name",
        "cnic",
        "folio_number",
        "fund_name",
        "issue_description",
    )

    FIELD_PROMPTS = {
        "en": {
            "full_name": "Please tell me your full name.",
            "cnic": "Please provide your 13 digit CNIC number without dashes.",
            "folio_number": "Please provide your folio number.",
            "fund_name": "Please tell me the fund name.",
            "issue_description": "Please describe the issue you need help with.",
        },
        "ur": {
            "full_name": "براہ کرم اپنا مکمل نام بتائیں۔",
            "cnic": "براہ کرم اپنا 13 ہندسوں کا CNIC نمبر بغیر ڈیش کے بتائیں۔",
            "folio_number": "براہ کرم اپنا فولیو نمبر بتائیں۔",
            "fund_name": "براہ کرم فنڈ کا نام بتائیں۔",
            "issue_description": "براہ کرم اپنا مسئلہ تفصیل سے بتائیں۔",
        },
    }

    LANGUAGE_PROMPT = (
        "Please choose your preferred language: English or Urdu. "
        "براہ کرم اپنی زبان منتخب کریں: English یا Urdu."
    )

    ESCALATION_TERMS = (
        "human",
        "representative",
        "agent",
        "urgent",
        "angry",
        "upset",
        "frustrated",
        "complaint",
        "failed attempts",
        "many times",
        "again and again",
        "supervisor",
        "manager",
        "insaan",
        "انسان",
        "نمائندہ",
        "فوری",
        "ناراض",
        "پریشان",
        "شکایت",
    )

    def __init__(self, call_repository: CallRepository, ticket_service: TicketService) -> None:
        self.call_repository = call_repository
        self.ticket_service = ticket_service

    def start_conversation(self) -> ConversationTurnResponse:
        try:
            call = self.call_repository.create_inbound()
        except SQLAlchemyError as exc:
            raise ConversationPersistenceError("Could not create call conversation.") from exc

        return self._response(call=call, agent_response=self.LANGUAGE_PROMPT)

    def handle_message(self, call_id: int, caller_input: str) -> ConversationTurnResponse:
        call = self._get_call(call_id)
        normalized_input = caller_input.strip()

        if self._is_unclear(normalized_input):
            return self._fallback(call)

        if call.current_step == "awaiting_language":
            return self._handle_language_selection(call, normalized_input)

        if self._detect_escalation(normalized_input):
            call.escalation_detected = True

        field_name = call.current_step
        validator = self._validator_for(field_name)
        if field_name in self.REQUIRED_FIELDS and not validator(normalized_input):
            return self._fallback(call)

        collected_data = dict(call.collected_data or {})
        collected_data[field_name] = self._normalize_field_value(field_name, normalized_input)
        call.collected_data = collected_data

        missing_field = self._next_missing_field(collected_data)
        if missing_field is not None:
            call.current_step = missing_field
            call = self._save_call(call)
            prompt = self._field_prompt(call.language, missing_field)
            if call.escalation_detected:
                prompt = self._with_escalation_acknowledgement(call.language, prompt)
            return self._response(call=call, agent_response=prompt)

        return self._create_ticket_and_complete(call)

    def _handle_language_selection(self, call: Call, caller_input: str) -> ConversationTurnResponse:
        language = self._detect_language(caller_input)
        if language is None:
            return self._response(
                call=call,
                agent_response=(
                    "I did not catch that. Please say English or Urdu. "
                    "براہ کرم English یا Urdu کہیں۔"
                ),
            )

        call.language = language
        call.current_step = "full_name"
        call.collected_data = {}
        call = self._save_call(call)

        return self._response(call=call, agent_response=self._field_prompt(language, "full_name"))

    def _create_ticket_and_complete(self, call: Call) -> ConversationTurnResponse:
        data = call.collected_data or {}
        priority = "urgent" if call.escalation_detected else "normal"
        ticket_in = TicketCreate(
            subject=f"Existing investor issue - {data['fund_name']}",
            description=(
                f"Full name: {data['full_name']}\n"
                f"CNIC: {data['cnic']}\n"
                f"Folio number: {data['folio_number']}\n"
                f"Fund name: {data['fund_name']}\n"
                f"Issue description: {data['issue_description']}"
            ),
            priority=priority,
            call_id=call.id,
        )

        try:
            ticket = self.ticket_service.create_ticket(ticket_in)
        except TicketPersistenceError as exc:
            raise ConversationPersistenceError("Could not create ticket from conversation.") from exc

        updated_data = dict(data)
        updated_data["ticket_id"] = ticket.id
        call.collected_data = updated_data
        call.current_step = "ticket_created"
        call.state = "completed"
        call.summary = ticket.description
        call = self._save_call(call)

        return self._response(
            call=call,
            agent_response=self._ticket_created_message(call.language, ticket.id),
            ticket_id=ticket.id,
        )

    def _get_call(self, call_id: int) -> Call:
        try:
            call = self.call_repository.get_by_id(call_id)
        except SQLAlchemyError as exc:
            raise ConversationPersistenceError("Could not retrieve call conversation.") from exc

        if call is None:
            raise ConversationNotFoundError(f"Call {call_id} was not found.")

        return call

    def _save_call(self, call: Call) -> Call:
        try:
            return self.call_repository.save(call)
        except SQLAlchemyError as exc:
            raise ConversationPersistenceError("Could not save call conversation.") from exc

    def _fallback(self, call: Call) -> ConversationTurnResponse:
        if call.current_step == "awaiting_language":
            return self._response(call=call, agent_response=self.LANGUAGE_PROMPT)

        return self._response(
            call=call,
            agent_response=self._unclear_message(call.language, call.current_step),
        )

    def _response(
        self,
        call: Call,
        agent_response: str,
        ticket_id: int | None = None,
    ) -> ConversationTurnResponse:
        return ConversationTurnResponse(
            call_id=call.id,
            language=call.language,
            state=call.state,
            current_step=call.current_step,
            agent_response=agent_response,
            ticket_id=ticket_id or (call.collected_data or {}).get("ticket_id"),
            escalation_detected=call.escalation_detected,
        )

    def _detect_language(self, caller_input: str) -> str | None:
        normalized = caller_input.lower()
        if normalized in {"1", "en"} or "english" in normalized:
            return "en"
        if normalized in {"2", "ur"} or "urdu" in normalized or "اردو" in caller_input:
            return "ur"
        return None

    def _detect_escalation(self, caller_input: str) -> bool:
        normalized = caller_input.lower()
        return any(term in normalized or term in caller_input for term in self.ESCALATION_TERMS)

    def _next_missing_field(self, data: dict[str, str]) -> str | None:
        for field_name in self.REQUIRED_FIELDS:
            if not data.get(field_name):
                return field_name
        return None

    def _field_prompt(self, language: str | None, field_name: str) -> str:
        return self.FIELD_PROMPTS.get(language or "en", self.FIELD_PROMPTS["en"])[field_name]

    def _unclear_message(self, language: str | None, field_name: str) -> str:
        if language == "ur":
            return f"معذرت، میں سمجھ نہیں سکا۔ {self._field_prompt(language, field_name)}"
        return f"Sorry, I did not understand. {self._field_prompt(language, field_name)}"

    def _with_escalation_acknowledgement(self, language: str | None, prompt: str) -> str:
        if language == "ur":
            return f"میں آپ کی درخواست انسانی نمائندے تک پہنچانے کے لیے نوٹ کر رہا ہوں۔ {prompt}"
        return f"I am noting that you may need a human representative. {prompt}"

    def _ticket_created_message(self, language: str | None, ticket_id: int) -> str:
        if language == "ur":
            return f"آپ کا ٹکٹ بنا دیا گیا ہے۔ ٹکٹ نمبر {ticket_id} ہے۔"
        return f"Your ticket has been created. Your ticket number is {ticket_id}."

    def _normalize_field_value(self, field_name: str, value: str) -> str:
        if field_name == "cnic":
            return "".join(character for character in value if character.isdigit())
        return value

    def _validator_for(self, field_name: str) -> Callable[[str], bool]:
        if field_name == "cnic":
            return lambda value: len("".join(character for character in value if character.isdigit())) == 13
        if field_name == "issue_description":
            return lambda value: len(value.strip()) >= 10
        return lambda value: len(value.strip()) >= 2

    def _is_unclear(self, caller_input: str) -> bool:
        normalized = caller_input.strip().lower()
        return normalized in {"", "?", "yes", "no", "ok", "okay", "haan", "جی", "ہاں"}

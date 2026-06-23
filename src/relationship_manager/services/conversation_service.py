from collections.abc import Callable
from datetime import date, datetime

from sqlalchemy.exc import SQLAlchemyError

from relationship_manager.core.exceptions import RelationshipManagerError
from relationship_manager.models.call import Call
from relationship_manager.models.investor import Investor
from relationship_manager.repositories.call_repository import CallRepository
from relationship_manager.repositories.investor_repository import InvestorRepository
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
        "cnic",
        "date_of_birth",
        "issue_description",
        "contact_number",
    )
    MANUAL_FIELDS = (
        "full_name",
        "folio_number",
        "fund_name",
        "issue_description",
        "contact_number",
    )
    MANUAL_FALLBACK_FIELDS = (
        "cnic",
        "date_of_birth",
        "full_name",
        "folio_number",
        "fund_name",
        "issue_description",
        "contact_number",
    )

    FIELD_PROMPTS = {
        "en": {
            "cnic": "Please share your 13 digit CNIC number, without dashes.",
            "date_of_birth": "Please share your date of birth in YYYY-MM-DD format.",
            "full_name": "May I have your full name, please?",
            "folio_number": "Please share your folio number.",
            "fund_name": "Which fund is this related to?",
            "issue_description": "Please briefly describe the issue you need help with.",
            "contact_number": "Please confirm the best contact number for follow-up.",
            "disambiguation": "I found more than one matching record. Please share your folio number or fund name.",
        },
        "ur": {
            "cnic": "Barah-e-karam apna 13 digit CNIC number baghair dashes ke bata dijiye.",
            "date_of_birth": "Barah-e-karam apni date of birth YYYY-MM-DD format mein bata dijiye.",
            "full_name": "Barah-e-karam apna mukammal naam bata dijiye.",
            "folio_number": "Barah-e-karam apna folio number bata dijiye.",
            "fund_name": "Yeh kis fund se related hai?",
            "issue_description": "Barah-e-karam mukhtasar tor par apna masla bata dijiye.",
            "contact_number": "Follow-up ke liye barah-e-karam apna behtareen contact number confirm kar dijiye.",
            "disambiguation": (
                "Mujhe ek se zyada matching records mile hain. "
                "Barah-e-karam apna folio number ya fund name bata dijiye."
            ),
        },
    }

    LANGUAGE_PROMPT = (
        "Assalam-o-Alaikum. Thank you for calling Emlaak Financials.\n\n"
        "For English, please say English.\n"
        "Urdu ke liye, barah-e-karam Urdu kahiye."
    )
    LANGUAGE_CONFIRMATION_PROMPTS = {
        "en": "I have noted your issue. Which language would you prefer to continue in: English or Urdu?",
        "ur": (
            "Main aap ka masla note kar raha hoon. "
            "Aap kis zaban mein baat karna pasand karenge? Urdu ya English?"
        ),
    }

    TEAM_REVIEW_MESSAGE = "Someone from our team will review this and be in touch shortly."
    ANGRY_OR_UPSET_MESSAGE = (
        "I understand your concern and appreciate your patience. "
        "I will make sure the issue is properly documented. "
        "Someone from our team will review this and be in touch shortly."
    )
    ANGRY_OR_UPSET_MESSAGE_UR = (
        "Main aap ki pareshani samajh sakta hoon aur aap ke sabr ki qadr karta hoon. "
        "Main yaqeen dilata hoon ke aap ka masla theek tarah se document kiya jayega. "
        "Hamari team mein se koi jald aap se rabta kare ga."
    )

    ESCALATION_TERMS = (
        "human",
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
        "fauri",
        "naraz",
        "pareshan",
        "shikayat",
    )
    ANGRY_OR_UPSET_TERMS = (
        "angry",
        "upset",
        "frustrated",
        "naraz",
        "pareshan",
        "gussa",
        "ghussa",
    )
    ROMAN_URDU_TERMS = (
        "mera",
        "meri",
        "mere",
        "masla",
        "pareshani",
        "pending hai",
        "paanch",
        "din",
        "nahi",
        "nahin",
        "rabta",
        "zaban",
        "urdu",
    )
    ISSUE_TERMS = (
        "issue",
        "problem",
        "pending",
        "transaction",
        "statement",
        "redemption",
        "dividend",
        "complaint",
        "masla",
        "pareshani",
        "nahi",
        "nahin",
    )

    def __init__(
        self,
        call_repository: CallRepository,
        ticket_service: TicketService,
        investor_repository: InvestorRepository,
    ) -> None:
        self.call_repository = call_repository
        self.ticket_service = ticket_service
        self.investor_repository = investor_repository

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
            return self._handle_language_or_pre_language_issue(call, normalized_input)

        if self._detect_escalation(normalized_input):
            call.escalation_detected = True

        if call.current_step == "date_of_birth":
            return self._handle_date_of_birth(call, normalized_input)

        if call.current_step == "disambiguation":
            return self._handle_disambiguation(call, normalized_input)

        field_name = call.current_step
        validator = self._validator_for(field_name)
        if field_name in {*self.REQUIRED_FIELDS, *self.MANUAL_FIELDS} and not validator(
            normalized_input
        ):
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
                prompt = self._with_escalation_acknowledgement(call.language, prompt, normalized_input)
            return self._response(call=call, agent_response=prompt)

        return self._create_ticket_and_complete(call)

    def _handle_language_or_pre_language_issue(
        self, call: Call, caller_input: str
    ) -> ConversationTurnResponse:
        language = self._detect_language(caller_input)
        if language is not None:
            return self._handle_language_selection(call, language)

        if self._looks_like_issue(caller_input):
            inferred_language = self._infer_language(caller_input)
            collected_data = dict(call.collected_data or {})
            collected_data["issue_description"] = caller_input
            collected_data["issue_received_before_language_selection"] = True
            collected_data["inferred_language"] = inferred_language
            call.collected_data = collected_data
            call = self._save_call(call)
            prompt_language = inferred_language or "en"
            return self._response(
                call=call,
                agent_response=self.LANGUAGE_CONFIRMATION_PROMPTS[prompt_language],
            )

        return self._response(
            call=call,
            agent_response=(
                "I did not catch that. Please say English or Urdu. "
                "Urdu ke liye, barah-e-karam Urdu kahiye."
            ),
        )

    def _handle_language_selection(self, call: Call, language: str) -> ConversationTurnResponse:
        call.language = language
        call.current_step = "cnic"
        call.collected_data = dict(call.collected_data or {})
        call = self._save_call(call)

        return self._response(call=call, agent_response=self._field_prompt(language, "cnic"))

    def _handle_date_of_birth(self, call: Call, caller_input: str) -> ConversationTurnResponse:
        parsed_date = self._parse_date_of_birth(caller_input)
        if parsed_date is None:
            return self._fallback(call)

        collected_data = dict(call.collected_data or {})
        collected_data["date_of_birth"] = parsed_date.isoformat()
        call.collected_data = collected_data

        matches = self.investor_repository.find_by_cnic_and_date_of_birth(
            collected_data["cnic"],
            parsed_date,
        )
        if len(matches) == 1:
            return self._handle_exact_investor_match(call, matches[0])
        if len(matches) > 1:
            collected_data["lookup_status"] = "multiple_matches"
            collected_data["candidate_investors"] = [self._investor_snapshot(match) for match in matches]
            call.collected_data = collected_data
            call.current_step = "disambiguation"
            call = self._save_call(call)
            return self._response(
                call=call,
                agent_response=self._field_prompt(call.language, "disambiguation"),
            )

        collected_data["lookup_status"] = "no_match"
        collected_data["team_review_reason"] = "client_lookup_no_match"
        call.collected_data = collected_data
        call.escalation_detected = True
        call.current_step = "full_name"
        call = self._save_call(call)
        return self._response(
            call=call,
            agent_response=self._no_match_message(call.language),
        )

    def _handle_exact_investor_match(
        self, call: Call, investor: Investor
    ) -> ConversationTurnResponse:
        collected_data = dict(call.collected_data or {})
        collected_data.update(self._investor_snapshot(investor))
        collected_data["lookup_status"] = "exact_match"
        call.investor_id = investor.id
        call.collected_data = collected_data
        missing_field = self._next_missing_field(collected_data)
        call.current_step = missing_field or "issue_description"
        call = self._save_call(call)
        return self._response(
            call=call,
            agent_response=self._record_confirmed_message(call.language, investor)
            + " "
            + self._field_prompt(call.language, call.current_step),
        )

    def _handle_disambiguation(self, call: Call, caller_input: str) -> ConversationTurnResponse:
        collected_data = dict(call.collected_data or {})
        normalized = caller_input.strip().lower()
        candidates = collected_data.get("candidate_investors", [])
        matches = [
            candidate
            for candidate in candidates
            if normalized in (candidate.get("folio_number") or "").lower()
            or normalized in (candidate.get("fund_name") or "").lower()
        ]

        if len(matches) == 1:
            collected_data.update(matches[0])
            collected_data["lookup_status"] = "resolved_multiple_match"
            call.investor_id = matches[0]["investor_id"]
            call.collected_data = collected_data
            missing_field = self._next_missing_field(collected_data)
            call.current_step = missing_field or "issue_description"
            call = self._save_call(call)
            return self._response(
                call=call,
                agent_response=self._record_confirmed_from_data_message(call.language, matches[0])
                + " "
                + self._field_prompt(call.language, call.current_step),
            )

        collected_data["team_review_reason"] = "client_lookup_multiple_matches_unresolved"
        call.collected_data = collected_data
        call.escalation_detected = True
        call.current_step = "full_name"
        call = self._save_call(call)
        return self._response(
            call=call,
            agent_response=self._multiple_match_fallback_message(call.language),
        )

    def _create_ticket_and_complete(self, call: Call) -> ConversationTurnResponse:
        data = call.collected_data or {}
        priority = "urgent" if call.escalation_detected else "normal"
        ticket_in = TicketCreate(
            subject=f"Existing investor issue - {data['fund_name']}",
            description=(
                f"Full name: {data['full_name']}\n"
                f"CNIC: {data['cnic']}\n"
                f"Date of birth: {data['date_of_birth']}\n"
                f"Folio number: {data['folio_number']}\n"
                f"Fund name: {data['fund_name']}\n"
                f"Issue description: {data['issue_description']}\n"
                f"Contact number: {data['contact_number']}\n"
                f"Lookup status: {data.get('lookup_status', 'manual')}\n"
                f"Team review reason: {data.get('team_review_reason')}\n"
                f"Escalation detected: {call.escalation_detected}"
            ),
            priority=priority,
            investor_id=call.investor_id,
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
        if normalized in {"2", "ur"} or "urdu" in normalized:
            return "ur"
        return None

    def _infer_language(self, caller_input: str) -> str | None:
        normalized = caller_input.lower()
        if any(term in normalized for term in ("my ", "has been", "for five days", "account")):
            return "en"
        words = set(normalized.replace(".", " ").replace(",", " ").split())
        if any(term in normalized for term in self.ROMAN_URDU_TERMS if " " in term):
            return "ur"
        if any(term in words for term in self.ROMAN_URDU_TERMS if " " not in term):
            return "ur"
        return None

    def _looks_like_issue(self, caller_input: str) -> bool:
        normalized = caller_input.lower()
        return len(normalized.split()) >= 4 and any(term in normalized for term in self.ISSUE_TERMS)

    def _detect_escalation(self, caller_input: str) -> bool:
        normalized = caller_input.lower()
        return any(term in normalized for term in self.ESCALATION_TERMS)

    def _is_angry_or_upset(self, caller_input: str) -> bool:
        normalized = caller_input.lower()
        return any(term in normalized for term in self.ANGRY_OR_UPSET_TERMS)

    def _next_missing_field(self, data: dict[str, str]) -> str | None:
        if data.get("lookup_status") in {"exact_match", "resolved_multiple_match"}:
            fields = self.REQUIRED_FIELDS
        else:
            fields = self.MANUAL_FALLBACK_FIELDS
        for field_name in fields:
            if not data.get(field_name):
                return field_name
        return None

    def _field_prompt(self, language: str | None, field_name: str) -> str:
        return self.FIELD_PROMPTS.get(language or "en", self.FIELD_PROMPTS["en"])[field_name]

    def _unclear_message(self, language: str | None, field_name: str) -> str:
        if language == "ur":
            return f"Maazrat, main wazeh tor par samajh nahi saka. {self._field_prompt(language, field_name)}"
        return f"Sorry, I did not catch that clearly. {self._field_prompt(language, field_name)}"

    def _with_escalation_acknowledgement(
        self, language: str | None, prompt: str, caller_input: str
    ) -> str:
        if self._is_angry_or_upset(caller_input):
            message = self.ANGRY_OR_UPSET_MESSAGE_UR if language == "ur" else self.ANGRY_OR_UPSET_MESSAGE
            return f"{message} {prompt}"
        if language == "ur":
            return f"Hamari team mein se koi jald aap se rabta kare ga. {prompt}"
        return f"{self.TEAM_REVIEW_MESSAGE} {prompt}"

    def _record_confirmed_message(self, language: str | None, investor: Investor) -> str:
        if language == "ur":
            return (
                f"Shukriya. Record {investor.full_name} ke naam se mil gaya hai, "
                f"fund {investor.fund_name}."
            )
        return (
            f"Thank you. I found your record under {investor.full_name}, "
            f"for {investor.fund_name}."
        )

    def _record_confirmed_from_data_message(
        self, language: str | None, data: dict[str, str]
    ) -> str:
        if language == "ur":
            return (
                f"Shukriya. Record {data['full_name']} ke naam se confirm ho gaya hai, "
                f"fund {data['fund_name']}."
            )
        return (
            f"Thank you. I confirmed your record under {data['full_name']}, "
            f"for {data['fund_name']}."
        )

    def _no_match_message(self, language: str | None) -> str:
        prompt = self._field_prompt(language, "full_name")
        if language == "ur":
            return (
                "Mujhe in details par exact record nahi mila. "
                "Hamari team mein se koi is ka review kare ga. "
                f"{prompt}"
            )
        return (
            "I could not find an exact record with those details. "
            "Someone from our team will review this and be in touch shortly. "
            f"{prompt}"
        )

    def _multiple_match_fallback_message(self, language: str | None) -> str:
        prompt = self._field_prompt(language, "full_name")
        if language == "ur":
            return (
                "Mujhe record confirm karne ke liye mazeed review chahiye. "
                "Hamari team mein se koi is ka review kare ga. "
                f"{prompt}"
            )
        return (
            "I could not confidently confirm the record from that detail. "
            "Someone from our team will review this and be in touch shortly. "
            f"{prompt}"
        )

    def _ticket_created_message(self, language: str | None, ticket_id: int) -> str:
        if language == "ur":
            return (
                f"Aap ka ticket bana diya gaya hai. Ticket number {ticket_id} hai. "
                "Hamari team mein se koi jald aap se rabta kare ga."
            )
        return (
            f"Your ticket has been created. Your ticket number is {ticket_id}. "
            f"{self.TEAM_REVIEW_MESSAGE}"
        )

    def _investor_snapshot(self, investor: Investor) -> dict[str, str | int | None]:
        return {
            "investor_id": investor.id,
            "full_name": investor.full_name,
            "cnic": investor.cnic,
            "date_of_birth": investor.date_of_birth.isoformat(),
            "folio_number": investor.folio_number,
            "fund_name": investor.fund_name,
            "retrieved_contact_number": investor.phone_number,
        }

    def _normalize_field_value(self, field_name: str, value: str) -> str:
        if field_name == "cnic":
            return "".join(character for character in value if character.isdigit())
        if field_name == "contact_number":
            return "".join(character for character in value if character.isdigit() or character == "+")
        return value

    def _validator_for(self, field_name: str) -> Callable[[str], bool]:
        if field_name == "cnic":
            return lambda value: len(
                "".join(character for character in value if character.isdigit())
            ) == 13
        if field_name == "date_of_birth":
            return lambda value: self._parse_date_of_birth(value) is not None
        if field_name == "issue_description":
            return lambda value: len(value.strip()) >= 10
        if field_name == "contact_number":
            return lambda value: 7 <= len(
                "".join(character for character in value if character.isdigit())
            ) <= 15
        return lambda value: len(value.strip()) >= 2

    def _parse_date_of_birth(self, value: str) -> date | None:
        for date_format in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
            try:
                return datetime.strptime(value.strip(), date_format).date()
            except ValueError:
                continue
        return None

    def _is_unclear(self, caller_input: str) -> bool:
        normalized = caller_input.strip().lower()
        return normalized in {"", "?", "yes", "no", "ok", "okay", "haan", "jee"}

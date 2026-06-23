# Phase 1 Conversation Design

## Scope

Phase 1 supports inbound existing-investor complaint and support calls only. The agent identifies the caller through a local client lookup, collects the complaint, confirms a callback number, and creates a support ticket.

Phase 1 does not handle new investor suitability, investment recommendations, outbound calling, Twilio, OpenAI Realtime, or ElevenLabs.

## Opening Script

The first agent message should be:

```text
Assalam-o-Alaikum. Thank you for calling Emlaak Financials.

For English, please say English.
Urdu ke liye, barah-e-karam Urdu kahiye.
```

Accepted language values:

- English: store as `en`
- Urdu: store as `ur`

If the caller gives an unclear language answer:

```text
I did not catch that. Please say English or Urdu. Urdu ke liye, barah-e-karam Urdu kahiye.
```

System should log:

- `event_type`: `language_selection_unclear`
- `caller_input`: raw input
- `call_state`: `awaiting_language`

Action: continue language selection.

## Lookup-First Flow

After language selection, the agent should not immediately ask for full name, folio number, and fund name. Instead:

1. Ask for CNIC.
2. Ask for date of birth.
3. Perform local client lookup using `cnic` plus `date_of_birth`.

Lookup outcomes:

- Exact match: retrieve client details and continue with issue collection.
- No match: fall back to manual collection and mark for team review.
- Multiple matches: ask for folio number or fund name to disambiguate.

Contact number confirmation remains required before ticket completion in every path.

## Required Fields

Lookup-first required fields:

- CNIC
- Date of birth
- Issue description
- Contact number

Retrieved from exact local match:

- Full name
- Folio number
- Fund name
- Stored client contact number, if available

Manual fallback fields when lookup fails:

- Full name
- Folio number
- Fund name
- Issue description
- Contact number

## Happy Path: Exact Match

1. Agent plays the opening script.
2. Caller selects English or Urdu.
3. Agent asks for CNIC.
4. Caller provides CNIC.
5. Agent asks for date of birth.
6. Caller provides date of birth.
7. System finds exactly one local client record.
8. Agent confirms the record naturally.
9. Agent asks for issue description.
10. Caller describes issue.
11. Agent asks caller to confirm best contact number.
12. Caller confirms or provides contact number.
13. System creates ticket using retrieved client details.
14. Agent gives ticket number and team review message.

English record confirmation:

```text
Thank you. I found your record under {full_name}, for {fund_name}. Please briefly describe the issue you need help with.
```

Urdu record confirmation:

```text
Shukriya. Record {full_name} ke naam se mil gaya hai, fund {fund_name}. Barah-e-karam mukhtasar tor par apna masla bata dijiye.
```

English completion:

```text
Your ticket has been created. Your ticket number is {ticket_id}. Someone from our team will review this and be in touch shortly.
```

Urdu completion:

```text
Aap ka ticket bana diya gaya hai. Ticket number {ticket_id} hai. Hamari team mein se koi jald aap se rabta kare ga.
```

System should log:

- `event_type`: `client_lookup_exact_match`
- `call_id`
- `investor_id`
- `cnic`
- `date_of_birth`
- `lookup_status`: `exact_match`

Action: continue to issue description, confirm contact number, create ticket.

## No Match Flow

If no local client record matches CNIC plus date of birth:

English response:

```text
I could not find an exact record with those details. Someone from our team will review this and be in touch shortly. May I have your full name, please?
```

Urdu response:

```text
Mujhe in details par exact record nahi mila. Hamari team mein se koi is ka review kare ga. Barah-e-karam apna mukammal naam bata dijiye.
```

System should log:

- `event_type`: `client_lookup_no_match`
- `call_id`
- `cnic`
- `date_of_birth`
- `lookup_status`: `no_match`
- `team_review_reason`: `client_lookup_no_match`

Action: fall back to manual collection, collect contact number, create ticket, and mark for team review.

Manual fallback collection order:

1. Full name
2. Folio number
3. Fund name
4. Issue description
5. Contact number

## Multiple Match Flow

If more than one local client record matches CNIC plus date of birth:

English response:

```text
I found more than one matching record. Please share your folio number or fund name.
```

Urdu response:

```text
Mujhe ek se zyada matching records mile hain. Barah-e-karam apna folio number ya fund name bata dijiye.
```

System should log:

- `event_type`: `client_lookup_multiple_matches`
- `call_id`
- `cnic`
- `date_of_birth`
- `candidate_count`
- `lookup_status`: `multiple_matches`

Action: ask for folio number or fund name.

If the folio number or fund name resolves to exactly one record:

- Store retrieved client details.
- Continue to issue description.
- Confirm contact number.
- Create ticket.

If still unresolved:

- Fall back to manual collection.
- Mark for team review.

## Field Prompts

English:

- CNIC: `Please share your 13 digit CNIC number, without dashes.`
- Date of birth: `Please share your date of birth in YYYY-MM-DD format.`
- Full name fallback: `May I have your full name, please?`
- Folio number fallback: `Please share your folio number.`
- Fund name fallback: `Which fund is this related to?`
- Issue description: `Please briefly describe the issue you need help with.`
- Contact number: `Please confirm the best contact number for follow-up.`

Urdu:

- CNIC: `Barah-e-karam apna 13 digit CNIC number baghair dashes ke bata dijiye.`
- Date of birth: `Barah-e-karam apni date of birth YYYY-MM-DD format mein bata dijiye.`
- Full name fallback: `Barah-e-karam apna mukammal naam bata dijiye.`
- Folio number fallback: `Barah-e-karam apna folio number bata dijiye.`
- Fund name fallback: `Yeh kis fund se related hai?`
- Issue description: `Barah-e-karam mukhtasar tor par apna masla bata dijiye.`
- Contact number: `Follow-up ke liye barah-e-karam apna behtareen contact number confirm kar dijiye.`

## Issue Before Language Selection

Examples:

- `Meri transaction 5 din se pending hai.`
- `Meri transaction paanch din se pending hai.`
- `My transaction has been pending for five days.`

Expected behavior:

- Do not discard the issue.
- Infer likely language from caller input if possible.
- Store the issue description immediately in `collected_data`.
- Ask the language confirmation question.
- After language is selected, continue with CNIC and date of birth lookup.

English response:

```text
I have noted your issue. Which language would you prefer to continue in: English or Urdu?
```

Urdu response:

```text
Main aap ka masla note kar raha hoon. Aap kis zaban mein baat karna pasand karenge? Urdu ya English?
```

System should log:

- `event_type`: `issue_received_before_language_selection`
- `caller_input`: raw input
- `inferred_language`: `en` or `ur` if detected
- `action`: `store issue_description, ask language confirmation, continue lookup after language is selected`

Action: store issue description, ask language confirmation, continue lookup. Do not create ticket until identity flow and contact number confirmation are complete.

## Escalation Wording

General team review wording:

```text
Someone from our team will review this and be in touch shortly.
```

Urdu:

```text
Hamari team mein se koi jald aap se rabta kare ga.
```

Warmer angry/upset caller wording:

```text
I understand your concern and appreciate your patience. I will make sure the issue is properly documented. Someone from our team will review this and be in touch shortly.
```

Urdu:

```text
Main aap ki pareshani samajh sakta hoon aur aap ke sabr ki qadr karta hoon. Main yaqeen dilata hoon ke aap ka masla theek tarah se document kiya jayega. Hamari team mein se koi jald aap se rabta kare ga.
```

The agent should still collect or confirm contact number before completing the call.

## Edge Cases

### Customer Refuses CNIC

System should log:

- `event_type`: `required_field_refused`
- `field`: `cnic`
- `call_id`
- `language`
- `caller_input`
- `team_review_reason`: `identity_information_refused`

Action: explain that CNIC is used for secure lookup. If caller still refuses, fall back to manual collection, collect contact number, create ticket, and mark for team review.

### Customer Does Not Know Date Of Birth

System should log:

- `event_type`: `required_field_unknown`
- `field`: `date_of_birth`
- `call_id`
- `language`
- `caller_input`
- `team_review_reason`: `date_of_birth_unknown`

Action: fall back to manual collection, collect contact number, create ticket, and mark for team review.

### Customer Mixes Urdu And English

Action: continue in selected language. Do not switch language unless caller explicitly asks.

### Customer Is Angry Or Upset

Action: acknowledge warmly, mark for review, continue collecting required lookup/manual fields, confirm contact number, create urgent ticket.

### Customer Wants A Team Member To Call Back

Action: acknowledge callback request, continue collecting required lookup/manual fields, confirm contact number, create urgent ticket.

### Customer Has Multiple Issues

Action: record the main issue and include additional issues in ticket notes. Create one ticket in Phase 1 unless separate handling is clearly required.

### Customer Gives Unclear Answer

Action: repeat the current prompt. If unclear input repeats several times, collect or confirm contact number if possible, create a partial ticket when there is enough context, and mark for review.

### Customer Already Called Before

Action: mark as repeated contact, continue lookup/manual collection, confirm contact number, create urgent ticket.

## Ticket Creation Rules

Create a ticket when:

- Exact-match lookup details are retrieved, issue description is collected, and contact number is confirmed.
- Multiple-match lookup is resolved, issue description is collected, and contact number is confirmed.
- Lookup fails and manual fallback fields plus contact number are collected.

Ticket priority:

- `normal`: standard complaint with exact or resolved lookup and no escalation signal
- `urgent`: angry/upset caller, callback request, repeated failed attempts, lookup failure, unresolved multiple match, or identity/account data missing

Ticket description should include:

- Full name
- CNIC
- Date of birth
- Folio number
- Fund name
- Issue description
- Contact number
- Lookup status
- Team review reason, if any
- Escalation flag
- Language selected

## Conversation State Rules

Recommended call states:

- `awaiting_language`
- `cnic`
- `date_of_birth`
- `disambiguation`
- `full_name`
- `folio_number`
- `fund_name`
- `issue_description`
- `contact_number`
- `ticket_created`
- `completed`

For each caller turn, store:

- `call_id`
- selected language
- current step
- raw caller input
- extracted field, if any
- lookup status
- investor ID, when matched
- contact number, once confirmed
- fallback count
- escalation flag
- ticket ID, once created

## Phase 2 Extension Point

Phase 2 can add new-investor guidance by branching after language selection:

- Existing investor support
- New investor guidance
- Suitability assessment

Phase 1 should keep lookup, field collection, escalation detection, contact number confirmation, and ticket creation modular so the same components can be reused in future flows.

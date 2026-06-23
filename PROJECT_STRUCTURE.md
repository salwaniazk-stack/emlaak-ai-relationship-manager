# Project Structure

## Root Files

- `README.md`: High-level project overview.
- `PROJECT_STRUCTURE.md`: Explains the purpose of each folder and placeholder file.
- `pyproject.toml`: Python project metadata, dependencies, and tool configuration.
- `.env.example`: Environment variable template for local development and deployment.
- `.gitignore`: Files and folders that should not be committed.
- `Dockerfile`: Container image definition for production deployment.
- `docker-compose.yml`: Local development services such as API and MySQL.
- `alembic.ini`: Alembic migration configuration.

## `src/relationship_manager`

Main application package.

- `main.py`: FastAPI application factory entry point.
- `__init__.py`: Marks the directory as a Python package.

### `api`

HTTP and webhook interface layer.

- `deps.py`: Shared FastAPI dependencies such as database sessions and auth context.
- `router.py`: Root API router that includes versioned routers.
- `v1/router.py`: Version 1 API router.
- `v1/health.py`: Health and readiness endpoints.
- `v1/twilio.py`: Twilio voice webhook endpoints.
- `v1/tickets.py`: Ticket API endpoints.
- `v1/investors.py`: Investor support endpoints.
- `v1/escalations.py`: Human escalation endpoints.

### `core`

Application-wide configuration and runtime behavior.

- `config.py`: Typed settings loaded from environment variables.
- `constants.py`: Shared constants such as language codes and call states.
- `exceptions.py`: Application-specific exception classes.
- `security.py`: Request validation and authentication helpers.
- `lifecycle.py`: Startup and shutdown hooks.

### `db`

Database infrastructure.

- `base.py`: SQLAlchemy declarative base and model imports.
- `session.py`: Engine and session factory setup.
- `migrations/versions/.gitkeep`: Placeholder for Alembic migration revisions.

### `models`

SQLAlchemy ORM models.

- `investor.py`: Investor profile and account model placeholder.
- `call.py`: Voice call session model placeholder.
- `ticket.py`: Support ticket model placeholder.
- `escalation.py`: Human escalation model placeholder.
- `audit_log.py`: Compliance and operational audit log placeholder.
- `knowledge.py`: Knowledge base document metadata placeholder.

### `schemas`

Pydantic request and response models.

- `common.py`: Shared schema primitives.
- `investor.py`: Investor API schemas.
- `call.py`: Call lifecycle schemas.
- `ticket.py`: Ticket schemas.
- `escalation.py`: Escalation schemas.
- `knowledge.py`: Knowledge retrieval schemas.

### `repositories`

Database access layer. Keeps SQLAlchemy queries out of services and API handlers.

- `investor_repository.py`: Investor persistence operations.
- `call_repository.py`: Call persistence operations.
- `ticket_repository.py`: Ticket persistence operations.
- `escalation_repository.py`: Escalation persistence operations.
- `knowledge_repository.py`: Knowledge metadata persistence operations.

### `services`

Business logic and orchestration.

- `call_orchestrator.py`: Coordinates realtime calls, transcription, TTS, retrieval, and fallback flow.
- `investor_service.py`: Existing investor support logic.
- `suitability_service.py`: New investor suitability assessment logic.
- `ticket_service.py`: Ticket creation and update logic.
- `escalation_service.py`: Human handoff logic.
- `knowledge_service.py`: Retrieval workflow and answer grounding.
- `language_service.py`: Urdu/English detection and bilingual response policy.
- `fallback_service.py`: Error recovery and degraded-mode behavior.

### `integrations`

External provider clients and adapters.

- `twilio/client.py`: Twilio REST client wrapper.
- `twilio/webhooks.py`: Twilio signature and webhook parsing helpers.
- `openai/realtime.py`: OpenAI Realtime API adapter.
- `elevenlabs/client.py`: ElevenLabs TTS client wrapper.
- `sentry.py`: Sentry initialization.

### `workers`

Background and asynchronous processing.

- `tasks.py`: Background task registration placeholder.
- `call_events.py`: Async call-event processing placeholder.

### `observability`

Logging, metrics, tracing, and audit utilities.

- `logging.py`: Loguru configuration.
- `metrics.py`: Metrics instrumentation placeholder.
- `audit.py`: Audit event helper functions.

### `knowledge_base`

Knowledge base ingestion and retrieval support.

- `loaders.py`: Document loading placeholder.
- `chunking.py`: Text chunking placeholder.
- `retriever.py`: Retrieval interface placeholder.
- `prompts.py`: Retrieval and answer prompt templates.

### `prompts`

LLM prompt assets.

- `system_prompt.md`: Main relationship manager system prompt.
- `suitability_prompt.md`: Suitability assessment prompt.
- `escalation_prompt.md`: Human escalation decision prompt.

## `tests`

Automated tests.

- `conftest.py`: Shared pytest fixtures.
- `unit/test_health.py`: Unit test placeholder.
- `integration/test_twilio_webhook.py`: Integration test placeholder.

## `scripts`

Operational helper scripts.

- `run_dev.ps1`: Local development startup command.
- `create_db.py`: Database creation placeholder.
- `seed_knowledge_base.py`: Knowledge base seed placeholder.

## `docs`

Architecture and operations documentation.

- `architecture.md`: System architecture notes.
- `call_flow.md`: Inbound call lifecycle.
- `compliance.md`: Compliance, suitability, and audit considerations.
- `operations.md`: Deployment and incident operations notes.

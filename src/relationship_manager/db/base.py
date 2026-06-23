from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def import_models() -> None:
    """Import ORM models so Alembic can discover metadata."""
    from relationship_manager.models import audit_log, call, escalation, investor, knowledge, ticket

    _ = (audit_log, call, escalation, investor, knowledge, ticket)

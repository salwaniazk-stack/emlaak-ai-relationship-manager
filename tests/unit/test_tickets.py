import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from relationship_manager.api.deps import get_db
from relationship_manager.db.base import Base, import_models
from relationship_manager.main import app


@pytest.fixture
def ticket_client(client):
    import_models()
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)


def test_create_ticket(ticket_client):
    response = ticket_client.post(
        "/tickets",
        json={"subject": "Account help", "description": "Investor needs account support."},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["id"] == 1
    assert body["subject"] == "Account help"
    assert body["status"] == "open"
    assert body["priority"] == "normal"


def test_get_ticket(ticket_client):
    created = ticket_client.post(
        "/tickets",
        json={"subject": "Statement request", "description": "Investor requested a statement."},
    )
    ticket_id = created.json()["id"]

    response = ticket_client.get(f"/tickets/{ticket_id}")

    assert response.status_code == 200
    assert response.json()["id"] == ticket_id


def test_get_missing_ticket_returns_404(ticket_client):
    response = ticket_client.get("/tickets/999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Ticket not found."

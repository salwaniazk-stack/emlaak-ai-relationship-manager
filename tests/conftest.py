import pytest
from fastapi.testclient import TestClient

from relationship_manager.main import app


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)

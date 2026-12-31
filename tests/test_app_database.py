from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.repository import IncidentRepository


@pytest.fixture
def database_client() -> Iterator[tuple[TestClient, Engine]]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    session_factory = sessionmaker(
        bind=engine,
        class_=Session,
        autoflush=False,
        expire_on_commit=False,
    )
    app = create_app(
        IncidentRepository(session_factory),
        database_engine=engine,
    )
    with TestClient(app) as test_client:
        yield test_client, engine
    engine.dispose()


def test_database_backed_api_and_readiness(
    database_client: tuple[TestClient, Engine],
) -> None:
    client, _engine = database_client

    create_response = client.post(
        "/api/v1/incidents",
        json={
            "title": "Payment service unavailable",
            "description": "Checkout requests are failing.",
            "severity": "P1",
        },
    )

    assert create_response.status_code == 201
    incident_id = create_response.json()["id"]
    assert client.get(f"/api/v1/incidents/{incident_id}").status_code == 200
    assert client.get("/ready").json() == {"status": "ready"}


def test_readiness_returns_503_when_database_check_fails(
    database_client: tuple[TestClient, Engine],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, engine = database_client

    def fail_connect() -> None:
        raise SQLAlchemyError("database unavailable")

    monkeypatch.setattr(engine, "connect", fail_connect)
    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready"}

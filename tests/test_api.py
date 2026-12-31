from collections.abc import Iterator
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.repository import InMemoryIncidentRepository


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app(InMemoryIncidentRepository())) as test_client:
        yield test_client


def valid_incident() -> dict[str, str]:
    return {
        "title": "Payment service unavailable",
        "description": "Checkout requests are failing in production.",
        "severity": "P1",
    }


def test_health_and_readiness(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/ready").json() == {"status": "ready"}


def test_create_get_list_replace_and_delete_incident(client: TestClient) -> None:
    create_response = client.post("/api/v1/incidents", json=valid_incident())
    assert create_response.status_code == 201
    created = create_response.json()
    incident_id = UUID(created["id"])
    assert created["severity"] == "P1"
    assert created["status"] == "open"
    assert created["created_at"] == created["updated_at"]

    get_response = client.get(f"/api/v1/incidents/{incident_id}")
    assert get_response.status_code == 200
    assert get_response.json()["id"] == str(incident_id)

    list_response = client.get("/api/v1/incidents?limit=1&offset=0")
    assert list_response.status_code == 200
    assert list_response.json()["total"] == 1
    assert list_response.json()["items"][0]["id"] == str(incident_id)

    replacement = {
        **valid_incident(),
        "title": "Payment service recovered",
        "severity": "P2",
        "status": "resolved",
    }
    update_response = client.put(
        f"/api/v1/incidents/{incident_id}",
        json=replacement,
    )
    assert update_response.status_code == 200
    updated = update_response.json()
    assert updated["title"] == "Payment service recovered"
    assert updated["severity"] == "P2"
    assert updated["status"] == "resolved"
    assert updated["created_at"] == created["created_at"]
    assert updated["updated_at"] >= created["updated_at"]

    delete_response = client.delete(f"/api/v1/incidents/{incident_id}")
    assert delete_response.status_code == 204
    assert client.get(f"/api/v1/incidents/{incident_id}").status_code == 404


def test_rejects_invalid_incident_payload(client: TestClient) -> None:
    invalid = {**valid_incident(), "severity": "P0"}
    response = client.post("/api/v1/incidents", json=invalid)
    assert response.status_code == 422
    assert client.get("/api/v1/incidents").json()["total"] == 0


def test_rejects_blank_title_after_trimming(client: TestClient) -> None:
    invalid = {**valid_incident(), "title": "   "}
    response = client.post("/api/v1/incidents", json=invalid)
    assert response.status_code == 422


def test_missing_incident_returns_not_found(client: TestClient) -> None:
    incident_id = "00000000-0000-0000-0000-000000000001"
    response = client.get(f"/api/v1/incidents/{incident_id}")
    assert response.status_code == 404
    assert response.json() == {"detail": f"Incident {incident_id} not found"}


def test_malformed_id_and_invalid_pagination_return_validation_errors(
    client: TestClient,
) -> None:
    assert client.get("/api/v1/incidents/not-a-uuid").status_code == 422
    assert client.get("/api/v1/incidents?limit=101").status_code == 422
    assert client.get("/api/v1/incidents?offset=-1").status_code == 422

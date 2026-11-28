from conftest import make_event_payload
from fastapi.testclient import TestClient


def test_event_changes_are_audited(client: TestClient, admin_headers, admin):
    created = client.post("/api/v1/events", json=make_event_payload(), headers=admin_headers)
    assert created.status_code == 201

    response = client.get("/api/v1/audit-logs", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    entry = next(item for item in body["items"] if item["action"] == "event.create")
    assert entry["actor_email"] == admin.email
    assert entry["entity_id"] == created.json()["id"]
    assert entry["request_id"]


def test_audit_log_requires_admin(client: TestClient, member_headers):
    response = client.get("/api/v1/audit-logs", headers=member_headers)
    assert response.status_code == 403


def test_audit_pagination(client: TestClient, admin_headers):
    for index in range(3):
        client.post(
            "/api/v1/events",
            json=make_event_payload(title=f"Audited {index}"),
            headers=admin_headers,
        )

    first = client.get(
        "/api/v1/audit-logs", params={"page": 1, "page_size": 2}, headers=admin_headers
    ).json()
    # Three event creates plus the login that produced the auth headers.
    assert first["total"] >= 3
    assert len(first["items"]) == 2

import datetime
import uuid

from conftest import make_event_payload
from fastapi.testclient import TestClient


def create_event(client: TestClient, headers: dict[str, str], **overrides) -> dict:
    response = client.post("/api/v1/events", json=make_event_payload(**overrides), headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def future(days: int = 7) -> str:
    return (datetime.date.today() + datetime.timedelta(days=days)).isoformat()


def test_create_requires_authentication(client: TestClient):
    response = client.post("/api/v1/events", json=make_event_payload())
    assert response.status_code == 401


def test_organizer_can_create_event_with_ownership(
    client: TestClient, organizer, organizer_headers
):
    event = create_event(client, organizer_headers, title="  Hack Night  ", venue="Innovation Hall")
    assert event["title"] == "Hack Night"
    assert event["owner_id"] == str(organizer.id)
    assert event["registered_count"] == 0
    assert event["is_full"] is False


def test_admin_can_create_event(client: TestClient, admin_headers):
    event = create_event(client, admin_headers)
    assert uuid.UUID(event["id"])
    assert event["created_at"]


def test_member_cannot_create_events(client: TestClient, member_headers):
    response = client.post("/api/v1/events", json=make_event_payload(), headers=member_headers)
    assert response.status_code == 403


def test_create_validates_fields(client: TestClient, admin_headers):
    response = client.post(
        "/api/v1/events",
        json={"title": "Hi", "date": future(), "venue": "A"},
        headers=admin_headers,
    )
    assert response.status_code == 422
    fields = {detail["field"] for detail in response.json()["error"]["details"]}
    assert {"title", "venue"} <= fields


def test_create_rejects_invalid_date(client: TestClient, admin_headers):
    response = client.post(
        "/api/v1/events", json=make_event_payload(date="tomorrow"), headers=admin_headers
    )
    assert response.status_code == 422


def test_create_with_category(client: TestClient, category, admin_headers):
    event = create_event(client, admin_headers, category_id=str(category.id))
    assert event["category"]["slug"] == "workshops"


def test_create_rejects_unknown_category(client: TestClient, admin_headers):
    response = client.post(
        "/api/v1/events",
        json=make_event_payload(category_id=str(uuid.uuid4())),
        headers=admin_headers,
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "unknown_category"


def test_create_rejects_non_positive_capacity(client: TestClient, admin_headers):
    response = client.post(
        "/api/v1/events", json=make_event_payload(capacity=0), headers=admin_headers
    )
    assert response.status_code == 422


def test_list_returns_page_envelope(client: TestClient):
    response = client.get("/api/v1/events")
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "page": 1, "page_size": 10}


def test_list_paginates(client: TestClient, admin_headers):
    for day in range(1, 13):
        create_event(client, admin_headers, title=f"Event {day:02d}", date=future(day))

    first = client.get("/api/v1/events", params={"page": 1, "page_size": 5}).json()
    second = client.get("/api/v1/events", params={"page": 2, "page_size": 5}).json()

    assert first["total"] == 12
    assert len(first["items"]) == 5
    assert len(second["items"]) == 5
    assert first["items"][0]["title"] == "Event 01"
    assert second["items"][0]["title"] == "Event 06"


def test_list_sorts_descending(client: TestClient, admin_headers):
    create_event(client, admin_headers, title="Alpha", date=future(1))
    create_event(client, admin_headers, title="Charlie", date=future(3))
    create_event(client, admin_headers, title="Bravo", date=future(2))

    response = client.get("/api/v1/events", params={"sort": "title", "order": "desc"})
    titles = [item["title"] for item in response.json()["items"]]
    assert titles == ["Charlie", "Bravo", "Alpha"]


def test_list_rejects_bad_sort(client: TestClient):
    response = client.get("/api/v1/events", params={"sort": "password"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_search_matches_title_venue_and_description_case_insensitively(
    client: TestClient, admin_headers
):
    create_event(
        client, admin_headers, title="React Lab", venue="Lab 204", description="components"
    )
    create_event(
        client, admin_headers, title="Career Panel", venue="Main Theater", description="REACT jobs"
    )
    create_event(
        client, admin_headers, title="Git Basics", venue="Room 101", description="branching"
    )

    by_title = client.get("/api/v1/events", params={"search": "react"}).json()
    by_description = client.get("/api/v1/events", params={"search": "jobs"}).json()
    by_venue = client.get("/api/v1/events", params={"search": "theater"}).json()

    assert by_title["total"] == 2
    assert by_description["total"] == 1
    assert by_venue["items"][0]["title"] == "Career Panel"


def test_search_escapes_wildcards(client: TestClient, admin_headers):
    create_event(client, admin_headers, title="100% Attendance", venue="Hall A")
    create_event(client, admin_headers, title="Regular Event", venue="Hall B")

    response = client.get("/api/v1/events", params={"search": "%"})
    assert response.json()["total"] == 1


def test_filter_by_category(client: TestClient, category, admin_headers):
    create_event(client, admin_headers, title="Categorized", category_id=str(category.id))
    create_event(client, admin_headers, title="Uncategorized")

    response = client.get("/api/v1/events", params={"category": "workshops"})
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["title"] == "Categorized"


def test_filter_upcoming_only(client: TestClient, admin_headers):
    create_event(client, admin_headers, title="Past", date=future(-3))
    create_event(client, admin_headers, title="Future", date=future(3))

    everything = client.get("/api/v1/events").json()
    upcoming = client.get("/api/v1/events", params={"upcoming": "true"}).json()

    assert everything["total"] == 2
    assert upcoming["total"] == 1
    assert upcoming["items"][0]["title"] == "Future"


def test_next_event_returns_soonest_upcoming(client: TestClient, admin_headers):
    create_event(client, admin_headers, title="Later", date=future(10))
    create_event(client, admin_headers, title="Sooner", date=future(2))
    create_event(client, admin_headers, title="Past", date=future(-1))

    response = client.get("/api/v1/events/next")
    assert response.status_code == 200
    assert response.json()["title"] == "Sooner"


def test_next_event_can_be_empty(client: TestClient):
    response = client.get("/api/v1/events/next")
    assert response.status_code == 200
    assert response.json() is None


def test_get_event_by_id(client: TestClient, admin_headers):
    event = create_event(client, admin_headers)
    response = client.get(f"/api/v1/events/{event['id']}")
    assert response.status_code == 200
    assert response.json()["id"] == event["id"]


def test_get_unknown_event_returns_404(client: TestClient):
    response = client.get(f"/api/v1/events/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_patch_updates_only_provided_fields(client: TestClient, admin_headers):
    event = create_event(client, admin_headers)
    response = client.patch(
        f"/api/v1/events/{event['id']}",
        json={"description": "Updated details"},
        headers=admin_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["description"] == "Updated details"
    assert body["title"] == event["title"]


def test_patch_rejects_null_required_field(client: TestClient, admin_headers):
    event = create_event(client, admin_headers)
    response = client.patch(
        f"/api/v1/events/{event['id']}", json={"title": None}, headers=admin_headers
    )
    assert response.status_code == 422


def test_organizer_can_patch_own_event(client: TestClient, organizer_headers):
    event = create_event(client, organizer_headers)
    response = client.patch(
        f"/api/v1/events/{event['id']}",
        json={"title": "New title"},
        headers=organizer_headers,
    )
    assert response.status_code == 200
    assert response.json()["title"] == "New title"


def test_organizer_cannot_patch_someone_elses_event(
    client: TestClient, admin_headers, organizer_headers
):
    event = create_event(client, admin_headers)
    response = client.patch(
        f"/api/v1/events/{event['id']}",
        json={"title": "Hijacked"},
        headers=organizer_headers,
    )
    assert response.status_code == 403


def test_admin_can_patch_any_event(client: TestClient, organizer_headers, admin_headers):
    event = create_event(client, organizer_headers)
    response = client.patch(
        f"/api/v1/events/{event['id']}", json={"title": "Admin edit"}, headers=admin_headers
    )
    assert response.status_code == 200


def test_patch_requires_organizer_role(client: TestClient, member_headers, admin_headers):
    event = create_event(client, admin_headers)
    response = client.patch(
        f"/api/v1/events/{event['id']}",
        json={"title": "New title"},
        headers=member_headers,
    )
    assert response.status_code == 403


def test_delete_event(client: TestClient, admin_headers):
    event = create_event(client, admin_headers)
    response = client.delete(f"/api/v1/events/{event['id']}", headers=admin_headers)
    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/api/v1/events/{event['id']}").status_code == 404


def test_organizer_cannot_delete_someone_elses_event(
    client: TestClient, admin_headers, organizer_headers
):
    event = create_event(client, admin_headers)
    response = client.delete(f"/api/v1/events/{event['id']}", headers=organizer_headers)
    assert response.status_code == 403


def test_delete_requires_organizer_role(client: TestClient, member_headers, admin_headers):
    event = create_event(client, admin_headers)
    response = client.delete(f"/api/v1/events/{event['id']}", headers=member_headers)
    assert response.status_code == 403
    assert client.get(f"/api/v1/events/{event['id']}").status_code == 200


def test_rsvp_and_cancel(client: TestClient, admin_headers, member_headers):
    event = create_event(client, admin_headers)

    joined = client.put(f"/api/v1/events/{event['id']}/rsvp", headers=member_headers)
    assert joined.status_code == 200
    assert joined.json()["registered_count"] == 1
    assert joined.json()["my_rsvp"] == "going"

    again = client.put(f"/api/v1/events/{event['id']}/rsvp", headers=member_headers)
    assert again.status_code == 200
    assert again.json()["registered_count"] == 1

    cancelled = client.delete(f"/api/v1/events/{event['id']}/rsvp", headers=member_headers)
    assert cancelled.status_code == 204

    after = client.get(f"/api/v1/events/{event['id']}", headers=member_headers).json()
    assert after["registered_count"] == 0
    assert after["my_rsvp"] is None


def test_rsvp_respects_capacity(client: TestClient, admin_headers, member_headers):
    event = create_event(client, admin_headers, capacity=1)
    assert (
        client.put(f"/api/v1/events/{event['id']}/rsvp", headers=member_headers).status_code == 200
    )

    full = client.put(f"/api/v1/events/{event['id']}/rsvp", headers=admin_headers)
    assert full.status_code == 409
    assert full.json()["error"]["code"] == "event_full"

    client.delete(f"/api/v1/events/{event['id']}/rsvp", headers=member_headers)
    assert (
        client.put(f"/api/v1/events/{event['id']}/rsvp", headers=admin_headers).status_code == 200
    )


def test_rsvp_rejects_past_events(client: TestClient, admin_headers, member_headers):
    event = create_event(client, admin_headers, date=future(-1))
    response = client.put(f"/api/v1/events/{event['id']}/rsvp", headers=member_headers)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "event_passed"


def test_rsvp_requires_authentication(client: TestClient, admin_headers):
    event = create_event(client, admin_headers)
    assert client.put(f"/api/v1/events/{event['id']}/rsvp").status_code == 401


def test_list_personalizes_my_rsvp(client: TestClient, admin_headers, member_headers):
    first = create_event(client, admin_headers, title="First")
    create_event(client, admin_headers, title="Second", date=future(9))
    client.put(f"/api/v1/events/{first['id']}/rsvp", headers=member_headers)

    body = client.get("/api/v1/events", headers=member_headers).json()
    by_title = {item["title"]: item for item in body["items"]}
    assert by_title["First"]["my_rsvp"] == "going"
    assert by_title["Second"]["my_rsvp"] is None


def test_guest_list_is_owner_or_admin_only(
    client: TestClient, organizer_headers, admin_headers, member_headers, organizer
):
    event = create_event(client, organizer_headers)
    client.put(f"/api/v1/events/{event['id']}/rsvp", headers=member_headers)

    owner_view = client.get(
        f"/api/v1/events/{event['id']}/registrations", headers=organizer_headers
    )
    assert owner_view.status_code == 200
    assert owner_view.json()[0]["user_email"] == "member@test.dev"

    admin_view = client.get(f"/api/v1/events/{event['id']}/registrations", headers=admin_headers)
    assert admin_view.status_code == 200

    member_view = client.get(f"/api/v1/events/{event['id']}/registrations", headers=member_headers)
    assert member_view.status_code == 403


def test_categories_endpoint(client: TestClient, category):
    response = client.get("/api/v1/categories")
    assert response.status_code == 200
    assert response.json()[0]["slug"] == category.slug


def test_error_response_includes_request_id(client: TestClient):
    response = client.get(f"/api/v1/events/{uuid.uuid4()}")
    assert response.headers["x-request-id"] == response.json()["error"]["request_id"]

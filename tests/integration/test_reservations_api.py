"""Integration tests for /api/v1/reservations endpoints (RN-04, RN-05, RN-06)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


def _create_equipment(client: TestClient, asset_tag: str, status: str) -> None:
    resp = client.post(
        "/api/v1/equipments",
        json={"asset_tag": asset_tag, "equipment_type": "Notebook", "status": status},
    )
    assert resp.status_code == 201


@pytest.mark.parametrize("allowed_status", ["PERFECT", "RESTRICTED"])
def test_reservation_allowed_for_available_statuses(
    client: TestClient, allowed_status: str
) -> None:
    _create_equipment(client, "NB-OK", allowed_status)

    resp = client.post(
        "/api/v1/reservations",
        json={
            "asset_tag": "nb-ok",
            "requester_name": "Prof.ª Ana",
            "room_or_class": "Sala 04 / 2º Ano B",
            "starts_at": "2026-07-01T10:00:00Z",
            "ends_at": "2026-07-01T12:00:00Z",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["asset_tag"] == "NB-OK"
    assert body["status"] == "ACTIVE"


@pytest.mark.parametrize("blocked_status", ["UNUSABLE", "NEEDS_FORMAT", "MAINTENANCE"])
def test_reservation_blocked_for_unavailable_statuses(
    client: TestClient, blocked_status: str
) -> None:
    _create_equipment(client, "NB-BLK", blocked_status)

    resp = client.post(
        "/api/v1/reservations",
        json={
            "asset_tag": "NB-BLK",
            "requester_name": "Prof. Carlos",
            "room_or_class": "Lab 01",
            "starts_at": "2026-07-01T10:00:00Z",
            "ends_at": "2026-07-01T11:00:00Z",
        },
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "EQUIPMENT_UNAVAILABLE"


def test_reservation_conflict_detection_and_adjacent_windows(client: TestClient) -> None:
    _create_equipment(client, "NB-02", "PERFECT")

    base = client.post(
        "/api/v1/reservations",
        json={
            "asset_tag": "NB-02",
            "requester_name": "Prof.ª Maria",
            "room_or_class": "Sala 01",
            "starts_at": "2026-07-02T10:00:00Z",
            "ends_at": "2026-07-02T12:00:00Z",
        },
    )
    assert base.status_code == 201
    base_id = base.json()["id"]

    # Partial overlap, full containment, and identical window all must fail with 409
    overlapping_windows = [
        ("2026-07-02T09:00:00Z", "2026-07-02T10:30:00Z"),
        ("2026-07-02T11:30:00Z", "2026-07-02T13:00:00Z"),
        ("2026-07-02T10:30:00Z", "2026-07-02T11:30:00Z"),
        ("2026-07-02T09:00:00Z", "2026-07-02T13:00:00Z"),
    ]
    for start, end in overlapping_windows:
        conflict = client.post(
            "/api/v1/reservations",
            json={
                "asset_tag": "NB-02",
                "requester_name": "Prof. João",
                "room_or_class": "Sala 02",
                "starts_at": start,
                "ends_at": end,
            },
        )
        assert conflict.status_code == 409
        err = conflict.json()["error"]
        assert err["code"] == "RESERVATION_CONFLICT"
        assert err["details"]["conflicting_reservation_id"] == base_id

    # Adjacent windows (ending at 10:00 and starting at 12:00) MUST succeed
    before = client.post(
        "/api/v1/reservations",
        json={
            "asset_tag": "NB-02",
            "requester_name": "Prof. Pedro",
            "room_or_class": "Sala 03",
            "starts_at": "2026-07-02T08:00:00Z",
            "ends_at": "2026-07-02T10:00:00Z",
        },
    )
    after = client.post(
        "/api/v1/reservations",
        json={
            "asset_tag": "NB-02",
            "requester_name": "Prof.ª Clara",
            "room_or_class": "Sala 05",
            "starts_at": "2026-07-02T12:00:00Z",
            "ends_at": "2026-07-02T14:00:00Z",
        },
    )
    assert before.status_code == 201
    assert after.status_code == 201


def test_reservation_invalid_window_returns_422(client: TestClient) -> None:
    _create_equipment(client, "NB-03", "PERFECT")

    resp = client.post(
        "/api/v1/reservations",
        json={
            "asset_tag": "NB-03",
            "requester_name": "Prof.ª Ana",
            "room_or_class": "Sala 04",
            "starts_at": "2026-07-02T12:00:00Z",
            "ends_at": "2026-07-02T12:00:00Z",
        },
    )
    assert resp.status_code == 422


def test_return_and_cancel_release_window_and_prevent_double_close(client: TestClient) -> None:
    _create_equipment(client, "NB-05", "PERFECT")

    r1 = client.post(
        "/api/v1/reservations",
        json={
            "asset_tag": "NB-05",
            "requester_name": "Prof. A",
            "room_or_class": "Sala 1",
            "starts_at": "2026-07-03T10:00:00Z",
            "ends_at": "2026-07-03T12:00:00Z",
        },
    ).json()

    # Return r1 -> frees the exact same slot
    ret = client.post(f"/api/v1/reservations/{r1['id']}/return")
    assert ret.status_code == 200
    assert ret.json()["status"] == "RETURNED"

    # Closing again fails with 409
    double_close = client.post(f"/api/v1/reservations/{r1['id']}/cancel")
    assert double_close.status_code == 409
    assert double_close.json()["error"]["code"] == "RESERVATION_ALREADY_CLOSED"

    # Re-booking same window now succeeds
    r2 = client.post(
        "/api/v1/reservations",
        json={
            "asset_tag": "NB-05",
            "requester_name": "Prof. B",
            "room_or_class": "Sala 2",
            "starts_at": "2026-07-03T10:00:00Z",
            "ends_at": "2026-07-03T12:00:00Z",
        },
    )
    assert r2.status_code == 201

    # Cancel r2 -> frees the slot again
    cancel = client.post(f"/api/v1/reservations/{r2.json()['id']}/cancel")
    assert cancel.status_code == 200
    assert cancel.json()["status"] == "CANCELLED"

    # List filter by status
    listed = client.get(
        "/api/v1/reservations", params={"asset_tag": "NB-05", "status": "CANCELLED"}
    )
    assert len(listed.json()) == 1

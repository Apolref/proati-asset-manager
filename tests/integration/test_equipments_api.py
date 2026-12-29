"""Integration tests for /health and /api/v1/equipments endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_healthcheck(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "database": "connected"}


def test_dashboard_ui_served_at_root(client: TestClient) -> None:
    resp = client.get("/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "PROATI Asset Manager" in resp.text


def test_equipment_crud_and_case_insensitive_duplicate(client: TestClient) -> None:
    create_resp = client.post(
        "/api/v1/equipments",
        json={"asset_tag": " 17t ", "equipment_type": "Note", "status": "PERFECT"},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["asset_tag"] == "17T"
    assert created["equipment_type"] == "Notebook"
    assert created["status"] == "PERFECT"

    dup_resp = client.post(
        "/api/v1/equipments",
        json={"asset_tag": "17T", "equipment_type": "Notebook"},
    )
    assert dup_resp.status_code == 409
    assert dup_resp.json()["error"]["code"] == "EQUIPMENT_ALREADY_EXISTS"

    patch_resp = client.patch("/api/v1/equipments/17t", json={"status": "MAINTENANCE"})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "MAINTENANCE"

    get_resp = client.get("/api/v1/equipments/17T")
    assert get_resp.status_code == 200
    assert get_resp.json()["status"] == "MAINTENANCE"
    assert get_resp.json()["inspections"] == []

    del_resp = client.delete("/api/v1/equipments/17T")
    assert del_resp.status_code == 204

    not_found = client.get("/api/v1/equipments/17T")
    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "EQUIPMENT_NOT_FOUND"


def test_collect_upsert_preserves_manual_status_and_computes_alerts(client: TestClient) -> None:
    # 1st call: creates equipment with PENDING_DIAGNOSIS
    first = client.post(
        "/api/v1/equipments/collect",
        json={
            "asset_tag": "nb-04",
            "equipment_type": "Note",
            "hostname": "LAB-NB-04",
            "os_name": "Windows 11",
            "ram_total_gb": 8.0,
            "disk_total_gb": 200.0,
            "disk_free_gb": 100.0,
            "battery_percent": 90.0,
            "battery_plugged": True,
            "network_ok": True,
        },
    )
    assert first.status_code == 201
    assert first.json()["asset_tag"] == "NB-04"
    assert first.json()["status"] == "PENDING_DIAGNOSIS"
    assert first.json()["health_alerts"] == []

    # Team manually marks asset as UNUSABLE
    client.patch("/api/v1/equipments/NB-04", json={"status": "UNUSABLE"})

    # 2nd collect call: updates telemetry, computes alerts, does NOT overwrite manual status
    second = client.post(
        "/api/v1/equipments/collect",
        json={
            "asset_tag": "NB-04",
            "equipment_type": "Notebook",
            "status": "PERFECT",
            "hostname": "LAB-NB-04",
            "disk_total_gb": 200.0,
            "disk_free_gb": 10.0,
            "battery_percent": 12.0,
            "battery_plugged": False,
            "network_ok": False,
        },
    )
    assert second.status_code == 200
    body = second.json()
    assert body["status"] == "UNUSABLE"
    assert body["disk_free_gb"] == 10.0
    assert body["health_alerts"] == [
        "LOW_DISK_SPACE",
        "LOW_BATTERY",
        "NETWORK_UNAVAILABLE",
    ]


def test_list_equipments_filters_and_pagination(client: TestClient) -> None:
    client.post(
        "/api/v1/equipments/collect",
        json={
            "asset_tag": "NB-01",
            "equipment_type": "Notebook",
            "status": "PERFECT",
            "hostname": "HOST-ALPHA",
            "network_ok": True,
        },
    )
    client.post(
        "/api/v1/equipments/collect",
        json={
            "asset_tag": "NB-02",
            "equipment_type": "Notebook",
            "status": "UNUSABLE",
            "hostname": "HOST-BETA",
            "network_ok": False,
        },
    )
    client.post(
        "/api/v1/equipments/collect",
        json={
            "asset_tag": "DSK-01",
            "equipment_type": "Desktop",
            "status": "PERFECT",
            "hostname": "HOST-GAMMA",
            "network_ok": True,
        },
    )

    by_status = client.get("/api/v1/equipments", params={"status": "PERFECT"})
    assert len(by_status.json()) == 2

    by_type = client.get("/api/v1/equipments", params={"equipment_type": "Desktop"})
    assert [e["asset_tag"] for e in by_type.json()] == ["DSK-01"]

    by_alerts = client.get("/api/v1/equipments", params={"has_alerts": "true"})
    assert [e["asset_tag"] for e in by_alerts.json()] == ["NB-02"]

    by_search = client.get("/api/v1/equipments", params={"search": "ALPHA"})
    assert [e["asset_tag"] for e in by_search.json()] == ["NB-01"]

    paged = client.get("/api/v1/equipments", params={"limit": 1, "offset": 1})
    assert len(paged.json()) == 1

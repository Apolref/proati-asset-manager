"""Integration tests for /api/v1/equipments/{asset_tag}/inspections endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_inspections_append_only_history_and_status_sync(client: TestClient) -> None:
    client.post(
        "/api/v1/equipments",
        json={"asset_tag": "10T", "equipment_type": "Notebook", "status": "PENDING_DIAGNOSIS"},
    )

    first = client.post(
        "/api/v1/equipments/10t/inspections",
        json={
            "inspected_at": "2026-06-10",
            "functional_issues": "Placa de rede intermitente",
            "visual_issues": "Riscos superficiais",
            "status_snapshot": "RESTRICTED",
            "inspector_name": "Técnico A",
        },
    )
    assert first.status_code == 201
    assert first.json()["status_snapshot"] == "RESTRICTED"

    # Verify equipment status synced atomically
    eq = client.get("/api/v1/equipments/10T").json()
    assert eq["status"] == "RESTRICTED"
    assert len(eq["inspections"]) == 1

    # Second inspection on a later date
    second = client.post(
        "/api/v1/equipments/10T/inspections",
        json={
            "inspected_at": "2026-06-15",
            "functional_issues": "Placa de rede substituída e testada",
            "visual_issues": "Riscos superficiais",
            "status_snapshot": "PERFECT",
        },
    )
    assert second.status_code == 201

    history = client.get("/api/v1/equipments/10T/inspections")
    assert history.status_code == 200
    items = history.json()
    assert len(items) == 2
    assert items[0]["inspected_at"] == "2026-06-15"
    assert items[0]["status_snapshot"] == "PERFECT"
    assert items[1]["inspected_at"] == "2026-06-10"

    # Equipment status reflects latest inspection
    eq_after = client.get("/api/v1/equipments/10T").json()
    assert eq_after["status"] == "PERFECT"


def test_inspection_for_nonexistent_equipment_returns_404(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/equipments/UNKNOWN-99/inspections",
        json={"status_snapshot": "PERFECT"},
    )
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "EQUIPMENT_NOT_FOUND"

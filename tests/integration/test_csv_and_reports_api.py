"""Integration tests for CSV import/export and fleet summary report."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

SAMPLE_CSV_PATH = Path(__file__).resolve().parents[2] / "examples" / "sample_inventory.csv"


def test_csv_import_idempotency_summary_and_export_roundtrip(client: TestClient) -> None:
    csv_bytes = SAMPLE_CSV_PATH.read_bytes()

    # 1st import creates all 6 synthetic equipments and 6 inspections
    resp1 = client.post(
        "/api/v1/reports/import-csv",
        files={"file": ("sample_inventory.csv", csv_bytes, "text/csv")},
    )
    assert resp1.status_code == 200
    data1 = resp1.json()
    assert data1["created"] == 6
    assert data1["updated"] == 0
    assert data1["inspections_created"] == 6
    assert data1["errors"] == []

    # 2nd identical import is idempotent (no duplicate inspections)
    resp2 = client.post(
        "/api/v1/reports/import-csv",
        files={"file": ("sample_inventory.csv", csv_bytes, "text/csv")},
    )
    assert resp2.status_code == 200
    data2 = resp2.json()
    assert data2["created"] == 0
    assert data2["updated"] == 6
    assert data2["inspections_created"] == 0

    # Add telemetry with an alert on NB-01 so summary captures alerts too
    client.post(
        "/api/v1/equipments/collect",
        json={
            "asset_tag": "NB-01",
            "equipment_type": "Notebook",
            "network_ok": False,
        },
    )

    # Check summary report counts
    summary_resp = client.get("/api/v1/reports/summary")
    assert summary_resp.status_code == 200
    summary = summary_resp.json()
    assert summary["total_equipments"] == 6
    assert summary["by_type"] == {"Desktop": 1, "Notebook": 5}
    assert summary["by_status"]["PERFECT"] == 2
    assert summary["by_status"]["RESTRICTED"] == 1
    assert summary["by_status"]["NEEDS_FORMAT"] == 1
    assert summary["by_status"]["PENDING_DIAGNOSIS"] == 1
    assert summary["by_status"]["UNUSABLE"] == 1
    # Available = PERFECT (2) + RESTRICTED (1) + PENDING_DIAGNOSIS (1) = 4
    assert summary["available_for_reservation"] == 4
    assert summary["equipments_with_alerts"] == [
        {"asset_tag": "NB-01", "alerts": ["NETWORK_UNAVAILABLE"]}
    ]

    # Export CSV (all)
    export_all = client.get("/api/v1/reports/export-csv")
    assert export_all.status_code == 200
    assert "text/csv" in export_all.headers["content-type"]
    lines = [line for line in export_all.text.lstrip("\ufeff").splitlines() if line.strip()]
    assert len(lines) == 7  # 1 header + 6 rows
    assert lines[0].startswith("Id,SN (Número de Série),Patrimônio,Tipo,Avarias de Funcionamento")

    # Export CSV filtered by status=PERFECT (NB-02 + DSK-01)
    export_perfect = client.get("/api/v1/reports/export-csv", params={"status": "PERFECT"})
    perfect_lines = [
        line for line in export_perfect.text.lstrip("\ufeff").splitlines() if line.strip()
    ]
    assert len(perfect_lines) == 3


def test_import_empty_csv_returns_400(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/reports/import-csv",
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "EMPTY_CSV_FILE"

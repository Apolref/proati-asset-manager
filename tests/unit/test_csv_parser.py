"""Unit tests for tolerant PROATI CSV parser (RN-07)."""

from __future__ import annotations

from datetime import date

from proati.models.enums import EquipmentStatus
from proati.services.csv_service import parse_inventory_csv


def test_parse_inventory_csv_handles_headers_accents_newlines_and_unknown_status() -> None:
    raw_csv = (
        '\ufeff"Id","Tipo","Avarias de Funcionamento\n(Software/Hardware)",'
        '"Avarias Visuais (Físicas)","Status","Data inspeção","Link das fotos"\n'
        "17t,Note,Placa de rede intermitente,Bom Estado,Inutilizado,10/06/2026,\n"
        "10T,Note,Diagnóstico pendente,Webcam danificada,Prova Vunesp,2026-06-11,https://example.com/foto\n"
        ",Note,Sem ID,,Perfeito,10/06/2026,\n"
    )

    rows, errors = parse_inventory_csv(raw_csv)

    assert len(rows) == 2
    assert len(errors) == 1
    assert errors[0].row == 4

    r1, r2 = rows
    assert r1.asset_tag == "17T"
    assert r1.equipment_type == "Notebook"
    assert r1.status == EquipmentStatus.UNUSABLE
    assert r1.inspected_at == date(2026, 6, 10)
    assert r1.notes is None

    assert r2.asset_tag == "10T"
    assert r2.status == EquipmentStatus.PENDING_DIAGNOSIS
    assert r2.inspected_at == date(2026, 6, 11)
    assert r2.photo_url == "https://example.com/foto"
    assert r2.notes is not None and "Prova Vunesp" in r2.notes


def test_parse_inventory_csv_missing_id_column_reports_error() -> None:
    rows, errors = parse_inventory_csv("Tipo,Status\nNotebook,Perfeito\n")
    assert rows == []
    assert len(errors) == 1
    assert "Id" in errors[0].reason

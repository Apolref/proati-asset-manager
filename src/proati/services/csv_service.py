"""Tolerant CSV import/export service compatible with PROATI school inventory sheets (RN-07)."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from proati.models.enums import (
    ENUM_TO_STATUS_PT,
    EquipmentStatus,
    normalize_asset_tag,
    normalize_equipment_type,
    parse_status_pt,
    strip_accents,
)
from proati.models.equipment import Equipment
from proati.models.inspection import Inspection
from proati.schemas.report import CsvImportErrorItem, CsvImportResult

EXPORT_HEADERS = [
    "Id",
    "SN (Número de Série)",
    "Patrimônio",
    "Tipo",
    "Avarias de Funcionamento (Software/Hardware)",
    "Avarias Visuais (Físicas)",
    "Status",
    "Data inspeção",
    "Link das fotos",
]


@dataclass(slots=True)
class ParsedCsvRow:
    row_number: int
    asset_tag: str
    serial_number: str | None
    patrimony_number: str | None
    equipment_type: str
    functional_issues: str | None
    visual_issues: str | None
    status: EquipmentStatus
    inspected_at: date
    photo_url: str | None
    notes: str | None


def _normalize_header(header: str) -> str:
    collapsed = " ".join(header.replace("\n", " ").replace("\r", " ").split())
    return strip_accents(collapsed).lower()


def _resolve_column_map(fieldnames: list[str]) -> dict[str, str]:
    """Map canonical field names to raw CSV header keys."""
    mapping: dict[str, str] = {}
    for raw in fieldnames:
        norm = _normalize_header(raw)
        if norm in {"id", "asset_tag", "id patrimonio"}:
            mapping["asset_tag"] = raw
        elif norm in {"sn", "serial", "serial_number", "numero de serie"} or norm.startswith("sn "):
            mapping["serial_number"] = raw
        elif norm in {"patrimonio", "patrimony", "patrimony_number", "numero patrimonio"}:
            mapping["patrimony_number"] = raw
        elif norm in {"tipo", "type", "equipment_type"}:
            mapping["equipment_type"] = raw
        elif "funcionamento" in norm or "software/hardware" in norm or norm == "functional_issues":
            mapping["functional_issues"] = raw
        elif "visuais" in norm or "fisicas" in norm or norm == "visual_issues":
            mapping["visual_issues"] = raw
        elif norm == "status":
            mapping["status"] = raw
        elif "data" in norm and "inspec" in norm or norm == "inspected_at":
            mapping["inspected_at"] = raw
        elif "foto" in norm or norm == "photo_url":
            mapping["photo_url"] = raw
    return mapping


def parse_inspection_date(raw_value: str | None) -> tuple[date, str | None]:
    """Parse DD/MM/YYYY or YYYY-MM-DD; falls back to today with a note if absent/unparseable."""
    if raw_value is None or not raw_value.strip():
        return date.today(), "Data de inspeção ausente na planilha; usada data de importação."

    cleaned = raw_value.strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(cleaned, fmt).date(), None
        except ValueError:
            continue
    return (
        date.today(),
        f"Data não reconhecida na planilha ('{cleaned}'); usada data de importação.",
    )


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(value.split()).strip()
    return cleaned or None


def parse_inventory_csv(csv_text: str) -> tuple[list[ParsedCsvRow], list[CsvImportErrorItem]]:
    """Parse PROATI inventory CSV content into structured rows + per-row errors."""
    cleaned_text = csv_text.lstrip("\ufeff")
    reader = csv.DictReader(io.StringIO(cleaned_text))
    if not reader.fieldnames:
        return [], [CsvImportErrorItem(row=1, reason="Arquivo CSV vazio ou sem cabeçalho.")]

    col_map = _resolve_column_map(list(reader.fieldnames))
    if "asset_tag" not in col_map:
        return [], [
            CsvImportErrorItem(
                row=1,
                reason="Coluna obrigatória 'Id' (ou 'asset_tag') não encontrada no cabeçalho.",
            )
        ]

    parsed_rows: list[ParsedCsvRow] = []
    errors: list[CsvImportErrorItem] = []

    for row_idx, raw_row in enumerate(reader, start=2):
        raw_tag = raw_row.get(col_map["asset_tag"])
        if raw_tag is None or not raw_tag.strip():
            errors.append(
                CsvImportErrorItem(row=row_idx, reason="Linha ignorada: coluna 'Id' vazia.")
            )
            continue

        try:
            asset_tag = normalize_asset_tag(raw_tag)
        except ValueError as exc:
            errors.append(CsvImportErrorItem(row=row_idx, reason=str(exc)))
            continue

        raw_sn = _clean_optional(raw_row.get(col_map.get("serial_number", "")))
        if raw_sn and raw_sn.upper() == "NA":
            raw_sn = None
        raw_patrimony = _clean_optional(raw_row.get(col_map.get("patrimony_number", "")))
        raw_type = raw_row.get(col_map.get("equipment_type", ""), "")
        equipment_type = normalize_equipment_type(raw_type or "Notebook")
        functional = _clean_optional(raw_row.get(col_map.get("functional_issues", "")))
        visual = _clean_optional(raw_row.get(col_map.get("visual_issues", "")))
        status_enum, status_note = parse_status_pt(raw_row.get(col_map.get("status", "")))
        inspected_at, date_note = parse_inspection_date(
            raw_row.get(col_map.get("inspected_at", ""))
        )
        photo_url = _clean_optional(raw_row.get(col_map.get("photo_url", "")))

        notes_parts = [part for part in (status_note, date_note) if part]
        notes = " | ".join(notes_parts) if notes_parts else None

        parsed_rows.append(
            ParsedCsvRow(
                row_number=row_idx,
                asset_tag=asset_tag,
                serial_number=raw_sn,
                patrimony_number=raw_patrimony,
                equipment_type=equipment_type,
                functional_issues=functional,
                visual_issues=visual,
                status=status_enum,
                inspected_at=inspected_at,
                photo_url=photo_url,
                notes=notes,
            )
        )

    return parsed_rows, errors


def import_inventory_csv(db: Session, csv_text: str) -> CsvImportResult:
    """Import rows idempotently into equipments + inspections tables."""
    parsed_rows, errors = parse_inventory_csv(csv_text)
    created = 0
    updated = 0
    inspections_created = 0

    for row in parsed_rows:
        equipment = db.scalar(select(Equipment).where(Equipment.asset_tag == row.asset_tag))
        if equipment is None:
            equipment = Equipment(
                asset_tag=row.asset_tag,
                serial_number=row.serial_number,
                patrimony_number=row.patrimony_number,
                equipment_type=row.equipment_type,
                status=row.status,
            )
            db.add(equipment)
            db.flush()
            created += 1
        else:
            if row.serial_number:
                equipment.serial_number = row.serial_number
            if row.patrimony_number:
                equipment.patrimony_number = row.patrimony_number
            equipment.equipment_type = row.equipment_type
            equipment.status = row.status
            updated += 1

        # Idempotency check: avoid duplicating identical inspection on the same date
        existing_inspection = db.scalar(
            select(Inspection).where(
                Inspection.equipment_id == equipment.id,
                Inspection.inspected_at == row.inspected_at,
                Inspection.status_snapshot == row.status,
                Inspection.functional_issues == row.functional_issues,
                Inspection.visual_issues == row.visual_issues,
            )
        )
        if existing_inspection is None:
            db.add(
                Inspection(
                    equipment_id=equipment.id,
                    inspected_at=row.inspected_at,
                    functional_issues=row.functional_issues,
                    visual_issues=row.visual_issues,
                    status_snapshot=row.status,
                    photo_url=row.photo_url,
                    notes=row.notes,
                )
            )
            inspections_created += 1

    db.commit()
    return CsvImportResult(
        created=created,
        updated=updated,
        inspections_created=inspections_created,
        errors=errors,
    )


def export_inventory_csv(db: Session, status_filter: EquipmentStatus | None = None) -> str:
    """Export inventory as UTF-8 CSV (with BOM for Excel compatibility)."""
    stmt = (
        select(Equipment)
        .options(selectinload(Equipment.inspections))
        .order_by(Equipment.asset_tag.asc())
    )
    if status_filter is not None:
        stmt = stmt.where(Equipment.status == status_filter)

    equipments = list(db.scalars(stmt).all())

    buffer = io.StringIO()
    buffer.write("\ufeff")
    writer = csv.writer(buffer)
    writer.writerow(EXPORT_HEADERS)

    for eq in equipments:
        latest = eq.inspections[0] if eq.inspections else None
        writer.writerow(
            [
                eq.asset_tag,
                eq.serial_number or "",
                eq.patrimony_number or "",
                eq.equipment_type,
                latest.functional_issues if latest and latest.functional_issues else "",
                latest.visual_issues if latest and latest.visual_issues else "",
                ENUM_TO_STATUS_PT.get(eq.status, eq.status.value),
                latest.inspected_at.strftime("%d/%m/%Y") if latest else "",
                latest.photo_url if latest and latest.photo_url else "",
            ]
        )

    return buffer.getvalue()

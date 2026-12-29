"""Domain enums and normalization helpers."""

from __future__ import annotations

import unicodedata
from enum import StrEnum


class EquipmentStatus(StrEnum):
    PERFECT = "PERFECT"
    RESTRICTED = "RESTRICTED"
    NEEDS_FORMAT = "NEEDS_FORMAT"
    MAINTENANCE = "MAINTENANCE"
    PENDING_DIAGNOSIS = "PENDING_DIAGNOSIS"
    UNUSABLE = "UNUSABLE"


class ReservationStatus(StrEnum):
    ACTIVE = "ACTIVE"
    RETURNED = "RETURNED"
    CANCELLED = "CANCELLED"


BLOCKED_FOR_RESERVATION: frozenset[EquipmentStatus] = frozenset(
    {
        EquipmentStatus.UNUSABLE,
        EquipmentStatus.NEEDS_FORMAT,
        EquipmentStatus.MAINTENANCE,
    }
)

ENUM_TO_STATUS_PT: dict[EquipmentStatus, str] = {
    EquipmentStatus.PERFECT: "Perfeito",
    EquipmentStatus.RESTRICTED: "Funciona com Restrições",
    EquipmentStatus.NEEDS_FORMAT: "Formatar",
    EquipmentStatus.MAINTENANCE: "Em Manutenção",
    EquipmentStatus.PENDING_DIAGNOSIS: "Diagnóstico Pendente",
    EquipmentStatus.UNUSABLE: "Inutilizado",
}

_TYPE_ALIASES: dict[str, str] = {
    "note": "Notebook",
    "notebook": "Notebook",
    "laptop": "Notebook",
    "desktop": "Desktop",
    "pc": "Desktop",
    "projetor": "Projetor",
    "tablet": "Tablet",
}


def strip_accents(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def normalize_asset_tag(asset_tag: str) -> str:
    cleaned = asset_tag.strip().upper()
    if not cleaned:
        raise ValueError("asset_tag cannot be empty")
    return cleaned


def normalize_equipment_type(equipment_type: str) -> str:
    cleaned = equipment_type.strip()
    if not cleaned:
        return "Notebook"
    key = strip_accents(cleaned).lower()
    return _TYPE_ALIASES.get(key, cleaned)


def parse_status_pt(raw_status: str | None) -> tuple[EquipmentStatus, str | None]:
    """Parse PT-BR or enum status string; returns (status, preserved_label_note)."""
    if raw_status is None or not raw_status.strip():
        return EquipmentStatus.PENDING_DIAGNOSIS, None

    cleaned = raw_status.strip()
    upper = cleaned.upper()
    if upper in EquipmentStatus._value2member_map_:
        return EquipmentStatus(upper), None

    key = strip_accents(cleaned).lower()
    if "perfeito" in key:
        return EquipmentStatus.PERFECT, None
    if "restric" in key:
        return EquipmentStatus.RESTRICTED, None
    if "formatar" in key:
        return EquipmentStatus.NEEDS_FORMAT, None
    if "manutenc" in key or "garantia" in key:
        note = f"Rótulo original da planilha: {cleaned}" if "garantia" in key else None
        return EquipmentStatus.MAINTENANCE, note
    if "inutiliz" in key:
        return EquipmentStatus.UNUSABLE, None
    if "pendente" in key or "diagnostico" in key:
        return EquipmentStatus.PENDING_DIAGNOSIS, None

    return EquipmentStatus.PENDING_DIAGNOSIS, f"Rótulo original da planilha: {cleaned}"

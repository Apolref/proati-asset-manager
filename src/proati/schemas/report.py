"""Pydantic schemas for CSV import and summary report endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field


class CsvImportErrorItem(BaseModel):
    row: int
    reason: str


class CsvImportResult(BaseModel):
    created: int
    updated: int
    inspections_created: int
    errors: list[CsvImportErrorItem] = Field(default_factory=list)


class EquipmentAlertSummary(BaseModel):
    asset_tag: str
    alerts: list[str]


class FleetSummaryReport(BaseModel):
    total_equipments: int
    available_for_reservation: int
    availability_rate_percent: float
    by_status: dict[str, int]
    by_type: dict[str, int]
    active_reservations_now: int
    equipments_with_alerts: list[EquipmentAlertSummary] = Field(default_factory=list)

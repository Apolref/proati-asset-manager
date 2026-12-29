"""Pydantic schemas for Inspection endpoints."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from proati.models.enums import EquipmentStatus


class InspectionCreate(BaseModel):
    inspected_at: date = Field(default_factory=date.today)
    functional_issues: str | None = Field(default=None, max_length=2000)
    visual_issues: str | None = Field(default=None, max_length=2000)
    status_snapshot: EquipmentStatus
    photo_url: str | None = Field(default=None, max_length=500)
    inspector_name: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=2000)


class InspectionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    equipment_id: int
    inspected_at: date
    functional_issues: str | None
    visual_issues: str | None
    status_snapshot: EquipmentStatus
    photo_url: str | None
    inspector_name: str | None
    notes: str | None
    created_at: datetime

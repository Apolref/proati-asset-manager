"""Pydantic schemas for Equipment endpoints."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from proati.models.enums import (
    EquipmentStatus,
    normalize_asset_tag,
    normalize_equipment_type,
)
from proati.schemas.inspection import InspectionRead


class EquipmentCreate(BaseModel):
    asset_tag: str = Field(..., min_length=1, max_length=50, examples=["17T"])
    serial_number: str | None = Field(default=None, max_length=80)
    patrimony_number: str | None = Field(default=None, max_length=80)
    equipment_type: str = Field(default="Notebook", min_length=1, max_length=50)
    status: EquipmentStatus = Field(default=EquipmentStatus.PENDING_DIAGNOSIS)

    @field_validator("asset_tag")
    @classmethod
    def _clean_tag(cls, value: str) -> str:
        return normalize_asset_tag(value)

    @field_validator("equipment_type")
    @classmethod
    def _clean_type(cls, value: str) -> str:
        return normalize_equipment_type(value)


class EquipmentUpdate(BaseModel):
    serial_number: str | None = Field(default=None, max_length=80)
    patrimony_number: str | None = Field(default=None, max_length=80)
    equipment_type: str | None = Field(default=None, min_length=1, max_length=50)
    status: EquipmentStatus | None = None

    @field_validator("equipment_type")
    @classmethod
    def _clean_type(cls, value: str | None) -> str | None:
        return normalize_equipment_type(value) if value is not None else None


class EquipmentCollectPayload(BaseModel):
    asset_tag: str = Field(..., min_length=1, max_length=50, examples=["17T"])
    equipment_type: str = Field(default="Notebook", min_length=1, max_length=50)
    status: EquipmentStatus | None = Field(
        default=None,
        description=(
            "Usado apenas na criação; nunca sobrescreve status manual de ativo já existente."
        ),
    )
    hostname: str | None = Field(default=None, max_length=120)
    os_name: str | None = Field(default=None, max_length=120)
    cpu_model: str | None = Field(default=None, max_length=160)
    cpu_cores: int | None = Field(default=None, ge=1)
    ram_total_gb: float | None = Field(default=None, ge=0)
    disk_total_gb: float | None = Field(default=None, ge=0)
    disk_free_gb: float | None = Field(default=None, ge=0)
    battery_percent: float | None = Field(default=None, ge=0, le=100)
    battery_plugged: bool | None = None
    network_ok: bool | None = None
    ip_address: str | None = Field(default=None, max_length=45)

    @field_validator("asset_tag")
    @classmethod
    def _clean_tag(cls, value: str) -> str:
        return normalize_asset_tag(value)

    @field_validator("equipment_type")
    @classmethod
    def _clean_type(cls, value: str) -> str:
        return normalize_equipment_type(value)


class EquipmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_tag: str
    serial_number: str | None
    patrimony_number: str | None
    equipment_type: str
    status: EquipmentStatus
    hostname: str | None
    os_name: str | None
    cpu_model: str | None
    cpu_cores: int | None
    ram_total_gb: float | None
    disk_total_gb: float | None
    disk_free_gb: float | None
    battery_percent: float | None
    battery_plugged: bool | None
    network_ok: bool | None
    ip_address: str | None
    last_collected_at: datetime | None
    created_at: datetime
    updated_at: datetime
    health_alerts: list[str] = Field(default_factory=list)


class EquipmentDetailRead(EquipmentRead):
    inspections: list[InspectionRead] = Field(default_factory=list)

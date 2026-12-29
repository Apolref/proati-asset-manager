"""Pydantic schemas for Reservation endpoints."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from proati.models.enums import ReservationStatus, normalize_asset_tag


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


class ReservationCreate(BaseModel):
    asset_tag: str = Field(..., min_length=1, max_length=50, examples=["NB-02"])
    requester_name: str = Field(..., min_length=1, max_length=120, examples=["Prof.ª Ana"])
    room_or_class: str = Field(..., min_length=1, max_length=100, examples=["Sala 04 / 2º Ano B"])
    starts_at: datetime
    ends_at: datetime
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("asset_tag")
    @classmethod
    def _clean_tag(cls, value: str) -> str:
        return normalize_asset_tag(value)

    @field_validator("requester_name", "room_or_class")
    @classmethod
    def _strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned

    @model_validator(mode="after")
    def _validate_window(self) -> ReservationCreate:
        self.starts_at = _ensure_utc(self.starts_at)
        self.ends_at = _ensure_utc(self.ends_at)
        if self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be strictly after starts_at")
        return self


class ReservationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    equipment_id: int
    asset_tag: str
    requester_name: str
    room_or_class: str
    starts_at: datetime
    ends_at: datetime
    status: ReservationStatus
    notes: str | None
    created_at: datetime

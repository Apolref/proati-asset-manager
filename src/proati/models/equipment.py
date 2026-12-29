"""ORM model for IT equipment assets."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from proati.core.database import Base
from proati.models.enums import EquipmentStatus

if TYPE_CHECKING:
    from proati.models.inspection import Inspection
    from proati.models.reservation import Reservation


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Equipment(Base):
    __tablename__ = "equipments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    asset_tag: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    serial_number: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    patrimony_number: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    equipment_type: Mapped[str] = mapped_column(String(50), nullable=False, default="Notebook")
    status: Mapped[EquipmentStatus] = mapped_column(
        Enum(EquipmentStatus, native_enum=False, length=32),
        nullable=False,
        default=EquipmentStatus.PENDING_DIAGNOSIS,
    )

    hostname: Mapped[str | None] = mapped_column(String(120), nullable=True)
    os_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    cpu_model: Mapped[str | None] = mapped_column(String(160), nullable=True)
    cpu_cores: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ram_total_gb: Mapped[float | None] = mapped_column(Float, nullable=True)
    disk_total_gb: Mapped[float | None] = mapped_column(Float, nullable=True)
    disk_free_gb: Mapped[float | None] = mapped_column(Float, nullable=True)
    battery_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    battery_plugged: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    network_ok: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    last_collected_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    inspections: Mapped[list[Inspection]] = relationship(
        back_populates="equipment",
        cascade="all, delete-orphan",
        order_by="desc(Inspection.inspected_at), desc(Inspection.id)",
    )
    reservations: Mapped[list[Reservation]] = relationship(
        back_populates="equipment",
        cascade="all, delete-orphan",
        order_by="desc(Reservation.starts_at)",
    )

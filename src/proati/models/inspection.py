"""ORM model for append-only equipment inspection history."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from proati.core.database import Base
from proati.models.enums import EquipmentStatus

if TYPE_CHECKING:
    from proati.models.equipment import Equipment


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Inspection(Base):
    __tablename__ = "inspections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    equipment_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("equipments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    inspected_at: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    functional_issues: Mapped[str | None] = mapped_column(Text, nullable=True)
    visual_issues: Mapped[str | None] = mapped_column(Text, nullable=True)
    status_snapshot: Mapped[EquipmentStatus] = mapped_column(
        Enum(EquipmentStatus, native_enum=False, length=32),
        nullable=False,
    )
    photo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    inspector_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    equipment: Mapped[Equipment] = relationship(back_populates="inspections")

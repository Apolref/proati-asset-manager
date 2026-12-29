"""Fleet health and summary reporting service (RN-06)."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from proati.models.enums import BLOCKED_FOR_RESERVATION, EquipmentStatus, ReservationStatus
from proati.models.equipment import Equipment
from proati.models.reservation import Reservation
from proati.schemas.report import EquipmentAlertSummary, FleetSummaryReport
from proati.services.equipment_service import compute_health_alerts


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def build_summary_report(db: Session) -> FleetSummaryReport:
    equipments = list(db.scalars(select(Equipment).order_by(Equipment.asset_tag.asc())).all())
    total = len(equipments)

    status_counts: dict[str, int] = {status.value: 0 for status in EquipmentStatus}
    type_counter: Counter[str] = Counter()
    available = 0
    alerts_list: list[EquipmentAlertSummary] = []

    for eq in equipments:
        status_counts[eq.status.value] = status_counts.get(eq.status.value, 0) + 1
        type_counter[eq.equipment_type] += 1
        if eq.status not in BLOCKED_FOR_RESERVATION:
            available += 1
        alerts = compute_health_alerts(eq)
        if alerts:
            alerts_list.append(EquipmentAlertSummary(asset_tag=eq.asset_tag, alerts=alerts))

    now = datetime.now(UTC)
    active_reservations = list(
        db.scalars(select(Reservation).where(Reservation.status == ReservationStatus.ACTIVE)).all()
    )
    active_now = sum(
        1
        for res in active_reservations
        if _ensure_utc(res.starts_at) <= now <= _ensure_utc(res.ends_at)
    )

    availability_rate = round((available / total) * 100, 1) if total > 0 else 0.0

    return FleetSummaryReport(
        total_equipments=total,
        available_for_reservation=available,
        availability_rate_percent=availability_rate,
        by_status=status_counts,
        by_type=dict(sorted(type_counter.items())),
        active_reservations_now=active_now,
        equipments_with_alerts=alerts_list,
    )

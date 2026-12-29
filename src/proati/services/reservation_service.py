"""Business logic for equipment reservations (RN-04, RN-05, RN-06)."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from proati.core.exceptions import ConflictError, NotFoundError
from proati.models.enums import (
    BLOCKED_FOR_RESERVATION,
    ReservationStatus,
    normalize_asset_tag,
)
from proati.models.equipment import Equipment
from proati.models.reservation import Reservation
from proati.schemas.reservation import ReservationCreate, ReservationRead
from proati.services.equipment_service import get_equipment_or_404


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _to_read(reservation: Reservation, asset_tag: str | None = None) -> ReservationRead:
    tag = asset_tag or reservation.equipment.asset_tag
    return ReservationRead(
        id=reservation.id,
        equipment_id=reservation.equipment_id,
        asset_tag=tag,
        requester_name=reservation.requester_name,
        room_or_class=reservation.room_or_class,
        starts_at=_ensure_utc(reservation.starts_at),
        ends_at=_ensure_utc(reservation.ends_at),
        status=reservation.status,
        notes=reservation.notes,
        created_at=_ensure_utc(reservation.created_at),
    )


def create_reservation(db: Session, payload: ReservationCreate) -> ReservationRead:
    """Create a reservation after enforcing status and schedule-conflict rules."""
    equipment = get_equipment_or_404(db, payload.asset_tag)

    # RN-04: block unavailable equipment statuses
    if equipment.status in BLOCKED_FOR_RESERVATION:
        raise ConflictError(
            code="EQUIPMENT_UNAVAILABLE",
            message=(
                f"Equipment '{equipment.asset_tag}' cannot be reserved because its current "
                f"status is '{equipment.status.value}'."
            ),
            details={"asset_tag": equipment.asset_tag, "status": equipment.status.value},
        )

    # RN-05: detect overlapping ACTIVE reservations (adjacent intervals are allowed)
    active_reservations = list(
        db.scalars(
            select(Reservation).where(
                Reservation.equipment_id == equipment.id,
                Reservation.status == ReservationStatus.ACTIVE,
            )
        ).all()
    )
    for existing in active_reservations:
        existing_start = _ensure_utc(existing.starts_at)
        existing_end = _ensure_utc(existing.ends_at)
        if existing_start < payload.ends_at and existing_end > payload.starts_at:
            raise ConflictError(
                code="RESERVATION_CONFLICT",
                message=(
                    f"Equipment '{equipment.asset_tag}' already has an active reservation "
                    f"overlapping this period."
                ),
                details={
                    "conflicting_reservation_id": existing.id,
                    "existing_starts_at": existing_start.isoformat(),
                    "existing_ends_at": existing_end.isoformat(),
                },
            )

    reservation = Reservation(
        equipment_id=equipment.id,
        requester_name=payload.requester_name,
        room_or_class=payload.room_or_class,
        starts_at=payload.starts_at,
        ends_at=payload.ends_at,
        status=ReservationStatus.ACTIVE,
        notes=payload.notes,
    )
    db.add(reservation)
    db.commit()
    db.refresh(reservation)
    return _to_read(reservation, asset_tag=equipment.asset_tag)


def list_reservations(
    db: Session,
    asset_tag: str | None = None,
    status_filter: ReservationStatus | None = None,
    from_dt: datetime | None = None,
    to_dt: datetime | None = None,
) -> list[ReservationRead]:
    stmt = (
        select(Reservation)
        .options(joinedload(Reservation.equipment))
        .order_by(desc(Reservation.starts_at), desc(Reservation.id))
    )
    if asset_tag:
        clean_tag = normalize_asset_tag(asset_tag)
        stmt = stmt.join(Equipment).where(Equipment.asset_tag == clean_tag)
    if status_filter is not None:
        stmt = stmt.where(Reservation.status == status_filter)

    rows = list(db.scalars(stmt).all())
    results: list[ReservationRead] = []
    from_utc = _ensure_utc(from_dt) if from_dt is not None else None
    to_utc = _ensure_utc(to_dt) if to_dt is not None else None

    for row in rows:
        row_start = _ensure_utc(row.starts_at)
        row_end = _ensure_utc(row.ends_at)
        if from_utc is not None and row_end < from_utc:
            continue
        if to_utc is not None and row_start > to_utc:
            continue
        results.append(_to_read(row))
    return results


def _transition_reservation(
    db: Session, reservation_id: int, target_status: ReservationStatus
) -> ReservationRead:
    reservation = db.scalar(
        select(Reservation)
        .options(joinedload(Reservation.equipment))
        .where(Reservation.id == reservation_id)
    )
    if reservation is None:
        raise NotFoundError(
            code="RESERVATION_NOT_FOUND",
            message=f"Reservation {reservation_id} was not found.",
            details={"reservation_id": reservation_id},
        )
    if reservation.status != ReservationStatus.ACTIVE:
        raise ConflictError(
            code="RESERVATION_ALREADY_CLOSED",
            message=(
                f"Reservation {reservation_id} is already '{reservation.status.value}' "
                f"and cannot transition to '{target_status.value}'."
            ),
            details={
                "reservation_id": reservation_id,
                "current_status": reservation.status.value,
            },
        )

    reservation.status = target_status
    db.commit()
    db.refresh(reservation)
    return _to_read(reservation)


def return_reservation(db: Session, reservation_id: int) -> ReservationRead:
    return _transition_reservation(db, reservation_id, ReservationStatus.RETURNED)


def cancel_reservation(db: Session, reservation_id: int) -> ReservationRead:
    return _transition_reservation(db, reservation_id, ReservationStatus.CANCELLED)

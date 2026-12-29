"""Reservation REST endpoints (/api/v1/reservations)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from proati.api.deps import get_db
from proati.models.enums import ReservationStatus
from proati.schemas.reservation import ReservationCreate, ReservationRead
from proati.services import reservation_service

router = APIRouter(prefix="/reservations", tags=["Reservations"])


@router.post(
    "",
    response_model=ReservationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Criar reserva de equipamento (com validação de status e conflito)",
)
def create_reservation(
    payload: ReservationCreate,
    db: Session = Depends(get_db),
) -> ReservationRead:
    return reservation_service.create_reservation(db, payload)


@router.get(
    "",
    response_model=list[ReservationRead],
    summary="Listar reservas com filtros opcionais",
)
def list_reservations(
    asset_tag: str | None = Query(default=None),
    status_filter: ReservationStatus | None = Query(default=None, alias="status"),
    from_dt: datetime | None = Query(default=None),
    to_dt: datetime | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[ReservationRead]:
    return reservation_service.list_reservations(
        db=db,
        asset_tag=asset_tag,
        status_filter=status_filter,
        from_dt=from_dt,
        to_dt=to_dt,
    )


@router.post(
    "/{reservation_id}/return",
    response_model=ReservationRead,
    summary="Registrar devolução de equipamento reservado",
)
def return_reservation(
    reservation_id: int,
    db: Session = Depends(get_db),
) -> ReservationRead:
    return reservation_service.return_reservation(db, reservation_id)


@router.post(
    "/{reservation_id}/cancel",
    response_model=ReservationRead,
    summary="Cancelar reserva ativa",
)
def cancel_reservation(
    reservation_id: int,
    db: Session = Depends(get_db),
) -> ReservationRead:
    return reservation_service.cancel_reservation(db, reservation_id)

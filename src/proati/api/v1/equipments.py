"""Equipment REST endpoints (/api/v1/equipments)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from proati.api.deps import get_db
from proati.models.enums import EquipmentStatus
from proati.schemas.equipment import (
    EquipmentCollectPayload,
    EquipmentCreate,
    EquipmentDetailRead,
    EquipmentRead,
    EquipmentUpdate,
)
from proati.services import equipment_service

router = APIRouter(prefix="/equipments", tags=["Equipments"])


@router.post(
    "",
    response_model=EquipmentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Cadastrar equipamento manualmente",
)
def create_equipment(
    payload: EquipmentCreate,
    db: Session = Depends(get_db),
) -> EquipmentRead:
    return equipment_service.create_equipment(db, payload)


@router.post(
    "/collect",
    response_model=EquipmentRead,
    summary="Receber telemetria do coletor local (upsert idempotente)",
)
def collect_equipment(
    payload: EquipmentCollectPayload,
    response: Response,
    db: Session = Depends(get_db),
) -> EquipmentRead:
    equipment, created = equipment_service.collect_equipment(db, payload)
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return equipment


@router.get(
    "",
    response_model=list[EquipmentRead],
    summary="Listar equipamentos com filtros e paginação",
)
def list_equipments(
    status_filter: EquipmentStatus | None = Query(default=None, alias="status"),
    equipment_type: str | None = Query(default=None),
    search: str | None = Query(default=None),
    has_alerts: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[EquipmentRead]:
    return equipment_service.list_equipments(
        db=db,
        status=status_filter,
        equipment_type=equipment_type,
        search=search,
        has_alerts=has_alerts,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{asset_tag}",
    response_model=EquipmentDetailRead,
    summary="Obter detalhes do equipamento, alertas e histórico de inspeções",
)
def get_equipment(
    asset_tag: str,
    db: Session = Depends(get_db),
) -> EquipmentDetailRead:
    equipment = equipment_service.get_equipment_or_404(db, asset_tag, with_inspections=True)
    return equipment_service.to_equipment_detail(equipment)


@router.patch(
    "/{asset_tag}",
    response_model=EquipmentRead,
    summary="Atualizar status ou tipo do equipamento",
)
def update_equipment(
    asset_tag: str,
    payload: EquipmentUpdate,
    db: Session = Depends(get_db),
) -> EquipmentRead:
    return equipment_service.update_equipment(db, asset_tag, payload)


@router.delete(
    "/{asset_tag}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remover equipamento",
)
def delete_equipment(
    asset_tag: str,
    db: Session = Depends(get_db),
) -> Response:
    equipment_service.delete_equipment(db, asset_tag)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

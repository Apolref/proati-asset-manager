"""Inspection REST endpoints (/api/v1/equipments/{asset_tag}/inspections)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from proati.api.deps import get_db
from proati.schemas.inspection import InspectionCreate, InspectionRead
from proati.services import inspection_service

router = APIRouter(prefix="/equipments/{asset_tag}/inspections", tags=["Inspections"])


@router.post(
    "",
    response_model=InspectionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar nova inspeção (append-only) e sincronizar status do ativo",
)
def create_inspection(
    asset_tag: str,
    payload: InspectionCreate,
    db: Session = Depends(get_db),
) -> InspectionRead:
    return inspection_service.create_inspection(db, asset_tag, payload)


@router.get(
    "",
    response_model=list[InspectionRead],
    summary="Listar histórico de inspeções do equipamento",
)
def list_inspections(
    asset_tag: str,
    db: Session = Depends(get_db),
) -> list[InspectionRead]:
    return inspection_service.list_inspections(db, asset_tag)

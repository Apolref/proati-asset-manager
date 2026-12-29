"""Business logic for append-only equipment inspections (RN-03)."""

from __future__ import annotations

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from proati.models.inspection import Inspection
from proati.schemas.inspection import InspectionCreate, InspectionRead
from proati.services.equipment_service import get_equipment_or_404


def create_inspection(db: Session, asset_tag: str, payload: InspectionCreate) -> InspectionRead:
    """Create an inspection entry and atomically sync Equipment.status (RN-03)."""
    equipment = get_equipment_or_404(db, asset_tag)

    inspection = Inspection(
        equipment_id=equipment.id,
        inspected_at=payload.inspected_at,
        functional_issues=payload.functional_issues,
        visual_issues=payload.visual_issues,
        status_snapshot=payload.status_snapshot,
        photo_url=payload.photo_url,
        inspector_name=payload.inspector_name,
        notes=payload.notes,
    )
    equipment.status = payload.status_snapshot

    db.add(inspection)
    db.commit()
    db.refresh(inspection)
    return InspectionRead.model_validate(inspection)


def list_inspections(db: Session, asset_tag: str) -> list[InspectionRead]:
    """List inspection history for an equipment, most recent first."""
    equipment = get_equipment_or_404(db, asset_tag)
    stmt = (
        select(Inspection)
        .where(Inspection.equipment_id == equipment.id)
        .order_by(desc(Inspection.inspected_at), desc(Inspection.id))
    )
    rows = db.scalars(stmt).all()
    return [InspectionRead.model_validate(row) for row in rows]

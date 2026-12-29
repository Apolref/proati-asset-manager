"""Business logic for Equipment CRUD, collector upsert, and health alerts (RN-01, RN-02)."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from proati.core.exceptions import ConflictError, NotFoundError
from proati.models.enums import EquipmentStatus, normalize_asset_tag
from proati.models.equipment import Equipment
from proati.schemas.equipment import (
    EquipmentCollectPayload,
    EquipmentCreate,
    EquipmentDetailRead,
    EquipmentRead,
    EquipmentUpdate,
)

LOW_DISK_THRESHOLD_RATIO = 0.15
LOW_BATTERY_THRESHOLD_PERCENT = 20.0


def compute_health_alerts(equipment: Equipment) -> list[str]:
    """Compute real-time hardware/network alerts from collected telemetry (RN-02)."""
    alerts: list[str] = []
    if (
        equipment.disk_total_gb is not None
        and equipment.disk_total_gb > 0
        and equipment.disk_free_gb is not None
        and (equipment.disk_free_gb / equipment.disk_total_gb) < LOW_DISK_THRESHOLD_RATIO
    ):
        alerts.append("LOW_DISK_SPACE")

    if (
        equipment.battery_percent is not None
        and equipment.battery_percent < LOW_BATTERY_THRESHOLD_PERCENT
        and equipment.battery_plugged is False
    ):
        alerts.append("LOW_BATTERY")

    if equipment.network_ok is False:
        alerts.append("NETWORK_UNAVAILABLE")

    return alerts


def to_equipment_read(equipment: Equipment) -> EquipmentRead:
    data = EquipmentRead.model_validate(equipment)
    data.health_alerts = compute_health_alerts(equipment)
    return data


def to_equipment_detail(equipment: Equipment) -> EquipmentDetailRead:
    data = EquipmentDetailRead.model_validate(equipment)
    data.health_alerts = compute_health_alerts(equipment)
    return data


def get_equipment_or_404(db: Session, asset_tag: str, with_inspections: bool = False) -> Equipment:
    clean_tag = normalize_asset_tag(asset_tag)
    stmt = select(Equipment).where(Equipment.asset_tag == clean_tag)
    if with_inspections:
        stmt = stmt.options(selectinload(Equipment.inspections))
    equipment = db.scalar(stmt)
    if equipment is None:
        raise NotFoundError(
            code="EQUIPMENT_NOT_FOUND",
            message=f"Equipment '{clean_tag}' was not found.",
            details={"asset_tag": clean_tag},
        )
    return equipment


def create_equipment(db: Session, payload: EquipmentCreate) -> EquipmentRead:
    existing = db.scalar(select(Equipment).where(Equipment.asset_tag == payload.asset_tag))
    if existing is not None:
        raise ConflictError(
            code="EQUIPMENT_ALREADY_EXISTS",
            message=f"Equipment '{payload.asset_tag}' already exists.",
            details={"asset_tag": payload.asset_tag},
        )

    equipment = Equipment(
        asset_tag=payload.asset_tag,
        serial_number=payload.serial_number,
        patrimony_number=payload.patrimony_number,
        equipment_type=payload.equipment_type,
        status=payload.status,
    )
    db.add(equipment)
    db.commit()
    db.refresh(equipment)
    return to_equipment_read(equipment)


def collect_equipment(db: Session, payload: EquipmentCollectPayload) -> tuple[EquipmentRead, bool]:
    """Upsert equipment telemetry without overwriting existing manual status (RN-02).

    Returns (EquipmentRead, created: bool).
    """
    now = datetime.now(UTC)
    equipment = db.scalar(select(Equipment).where(Equipment.asset_tag == payload.asset_tag))
    created = equipment is None

    if equipment is None:
        equipment = Equipment(
            asset_tag=payload.asset_tag,
            equipment_type=payload.equipment_type,
            status=payload.status or EquipmentStatus.PENDING_DIAGNOSIS,
        )
        db.add(equipment)

    equipment.hostname = payload.hostname
    equipment.os_name = payload.os_name
    equipment.cpu_model = payload.cpu_model
    equipment.cpu_cores = payload.cpu_cores
    equipment.ram_total_gb = payload.ram_total_gb
    equipment.disk_total_gb = payload.disk_total_gb
    equipment.disk_free_gb = payload.disk_free_gb
    equipment.battery_percent = payload.battery_percent
    equipment.battery_plugged = payload.battery_plugged
    equipment.network_ok = payload.network_ok
    equipment.ip_address = payload.ip_address
    equipment.last_collected_at = now

    db.commit()
    db.refresh(equipment)
    return to_equipment_read(equipment), created


def list_equipments(
    db: Session,
    status: EquipmentStatus | None = None,
    equipment_type: str | None = None,
    search: str | None = None,
    has_alerts: bool | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[EquipmentRead]:
    stmt = select(Equipment).order_by(Equipment.asset_tag.asc())
    if status is not None:
        stmt = stmt.where(Equipment.status == status)
    if equipment_type:
        stmt = stmt.where(Equipment.equipment_type.ilike(equipment_type.strip()))
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Equipment.asset_tag.ilike(pattern),
                Equipment.serial_number.ilike(pattern),
                Equipment.patrimony_number.ilike(pattern),
                Equipment.hostname.ilike(pattern),
                Equipment.os_name.ilike(pattern),
            )
        )

    rows = list(db.scalars(stmt).all())
    items = [to_equipment_read(row) for row in rows]
    if has_alerts is True:
        items = [item for item in items if item.health_alerts]
    elif has_alerts is False:
        items = [item for item in items if not item.health_alerts]

    return items[offset : offset + limit]


def update_equipment(db: Session, asset_tag: str, payload: EquipmentUpdate) -> EquipmentRead:
    equipment = get_equipment_or_404(db, asset_tag)
    if payload.serial_number is not None:
        equipment.serial_number = payload.serial_number.strip() or None
    if payload.patrimony_number is not None:
        equipment.patrimony_number = payload.patrimony_number.strip() or None
    if payload.equipment_type is not None:
        equipment.equipment_type = payload.equipment_type
    if payload.status is not None:
        equipment.status = payload.status
    db.commit()
    db.refresh(equipment)
    return to_equipment_read(equipment)


def delete_equipment(db: Session, asset_tag: str) -> None:
    equipment = get_equipment_or_404(db, asset_tag)
    db.delete(equipment)
    db.commit()

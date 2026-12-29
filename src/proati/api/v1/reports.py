"""CSV import/export and fleet summary report endpoints (/api/v1/reports)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from sqlalchemy.orm import Session

from proati.api.deps import get_db
from proati.core.exceptions import DomainError
from proati.models.enums import EquipmentStatus
from proati.schemas.report import CsvImportResult, FleetSummaryReport
from proati.services import csv_service, report_service

router = APIRouter(prefix="/reports", tags=["Reports & CSV"])


@router.post(
    "/import-csv",
    response_model=CsvImportResult,
    summary="Importar planilha CSV de controle de equipamentos (tolerante e idempotente)",
)
async def import_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> CsvImportResult:
    raw_bytes = await file.read()
    if not raw_bytes:
        raise DomainError(
            code="EMPTY_CSV_FILE",
            message="Uploaded CSV file is empty.",
            status_code=400,
        )

    try:
        csv_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        csv_text = raw_bytes.decode("latin-1")

    return csv_service.import_inventory_csv(db, csv_text)


@router.get(
    "/export-csv",
    summary="Exportar inventário atual em CSV (compatível com Excel/Google Sheets)",
)
def export_csv(
    status_filter: EquipmentStatus | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> Response:
    csv_content = csv_service.export_inventory_csv(db, status_filter=status_filter)
    return Response(
        content=csv_content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="proati_inventory.csv"'},
    )


@router.get(
    "/summary",
    response_model=FleetSummaryReport,
    summary="Resumo gerencial do parque tecnológico, disponibilidade e alertas",
)
def get_summary(db: Session = Depends(get_db)) -> FleetSummaryReport:
    return report_service.build_summary_report(db)

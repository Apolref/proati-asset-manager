"""API v1 router aggregator."""

from fastapi import APIRouter

from proati.api.v1 import equipments, inspections, reports, reservations

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(equipments.router)
api_v1_router.include_router(inspections.router)
api_v1_router.include_router(reservations.router)
api_v1_router.include_router(reports.router)

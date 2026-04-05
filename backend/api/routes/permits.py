"""Permit assessment and tracking routes."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ...db.database import get_db
from ...db import crud
from ..services.permit_classifier import PermitClassifier, ProjectInput
from ..services.firecrawl_client import FirecrawlClient, PERMIT_STATUS_SCHEMA

router = APIRouter()


class PermitCreate(BaseModel):
    permit_type: str
    reference_number: Optional[str] = None
    status: str = "not_started"


class PermitUpdate(BaseModel):
    status: Optional[str] = None
    reference_number: Optional[str] = None
    council_officer_name: Optional[str] = None
    council_officer_email: Optional[str] = None


@router.post("/projects/{project_id}/assess")
async def assess_project(project_id: int, db: AsyncSession = Depends(get_db)):
    """Run permit classifier on a project and return full assessment."""
    project = await crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    classifier = PermitClassifier()
    project_input = ProjectInput(
        council=project.council,
        zoning=project.zoning,
        project_type=project.project_type,
        development_type=project.development_type,
        gfa_m2=project.gross_floor_area_m2,
        height_m=project.height_m,
        storeys=project.storeys,
        site_area_m2=project.site_area_m2,
        is_heritage=project.is_heritage_area,
        is_bushfire=project.is_bushfire_zone,
        is_flood=project.is_flood_zone,
        is_coastal=project.is_coastal,
        prev_land_use=project.prev_land_use,
        veh_movements_per_day=project.veh_movements_per_day or 0,
        near_noise_source=project.near_noise_source,
        address=project.address,
        lot_dp=project.lot_dp,
    )

    assessment = await classifier.classify_project(project_input)
    return assessment.model_dump()


@router.get("/projects/{project_id}/permits")
async def list_permits(project_id: int, db: AsyncSession = Depends(get_db)):
    permits = await crud.list_permits_for_project(db, project_id)
    return [
        {
            "id": p.id,
            "permit_type": p.permit_type,
            "reference_number": p.reference_number,
            "status": p.status,
            "lodgement_date": p.lodgement_date.isoformat() if p.lodgement_date else None,
            "last_checked_at": p.last_checked_at.isoformat() if p.last_checked_at else None,
        }
        for p in permits
    ]


@router.post("/projects/{project_id}/permits")
async def create_permit(
    project_id: int, permit: PermitCreate, db: AsyncSession = Depends(get_db)
):
    project = await crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    result = await crud.create_permit(
        db, {"project_id": project_id, **permit.model_dump()}
    )
    return {"id": result.id, "permit_type": result.permit_type, "status": result.status}


@router.put("/permits/{permit_id}")
async def update_permit(
    permit_id: int, data: PermitUpdate, db: AsyncSession = Depends(get_db)
):
    permit = await crud.update_permit(db, permit_id, data.model_dump(exclude_none=True))
    if not permit:
        raise HTTPException(status_code=404, detail="Permit not found")
    return {"id": permit.id, "status": permit.status}


@router.post("/permits/{permit_id}/check-status")
async def check_permit_status(permit_id: int, db: AsyncSession = Depends(get_db)):
    """Scrape NSW Planning Portal for live permit status."""
    permit = await crud.get_permit(db, permit_id)
    if not permit:
        raise HTTPException(status_code=404, detail="Permit not found")

    if not permit.reference_number:
        raise HTTPException(
            status_code=422, detail="No reference number set — cannot check status"
        )

    fc = FirecrawlClient()
    try:
        portal_url = (
            f"https://www.planningportal.nsw.gov.au/track-application/"
            f"{permit.reference_number}"
        )
        result = await fc.extract_structured(portal_url, PERMIT_STATUS_SCHEMA)

        # Update permit in DB if we got data
        from datetime import datetime, timezone
        update_data = {"last_checked_at": datetime.now(timezone.utc)}
        if result.get("status"):
            update_data["status"] = result["status"]
        await crud.update_permit(db, permit_id, update_data)

        return {"permit_id": permit_id, "portal_data": result}
    except Exception as e:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to check status on Planning Portal: {str(e)}",
        )

"""Project CRUD routes."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ...db.database import get_db
from ...db import crud

router = APIRouter()


class ProjectCreate(BaseModel):
    name: str
    address: Optional[str] = None
    council: str
    zoning: str
    lot_dp: Optional[str] = None
    project_type: str
    development_type: str = "new_build"
    gross_floor_area_m2: Optional[float] = None
    height_m: Optional[float] = None
    storeys: Optional[int] = None
    site_area_m2: Optional[float] = None
    is_heritage_area: bool = False
    is_flood_zone: bool = False
    is_bushfire_zone: bool = False
    is_coastal: bool = False
    prev_land_use: Optional[str] = None
    veh_movements_per_day: Optional[int] = None
    near_noise_source: bool = False
    owner_telegram_id: Optional[str] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    council: Optional[str] = None
    zoning: Optional[str] = None
    lot_dp: Optional[str] = None
    project_type: Optional[str] = None
    development_type: Optional[str] = None
    gross_floor_area_m2: Optional[float] = None
    height_m: Optional[float] = None
    storeys: Optional[int] = None
    site_area_m2: Optional[float] = None
    is_heritage_area: Optional[bool] = None
    is_flood_zone: Optional[bool] = None
    is_bushfire_zone: Optional[bool] = None
    is_coastal: Optional[bool] = None


@router.post("/projects")
async def create_project(project: ProjectCreate, db: AsyncSession = Depends(get_db)):
    result = await crud.create_project(db, project.model_dump(exclude_none=True))
    return {"id": result.id, "name": result.name, "council": result.council}


@router.get("/projects")
async def list_projects(skip: int = 0, limit: int = 50, db: AsyncSession = Depends(get_db)):
    projects = await crud.list_projects(db, skip=skip, limit=limit)
    return [
        {
            "id": p.id,
            "name": p.name,
            "address": p.address,
            "council": p.council,
            "zoning": p.zoning,
            "project_type": p.project_type,
            "created_at": p.created_at.isoformat() if p.created_at else None,
        }
        for p in projects
    ]


@router.get("/projects/{project_id}")
async def get_project(project_id: int, db: AsyncSession = Depends(get_db)):
    project = await crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return {
        "id": project.id,
        "name": project.name,
        "address": project.address,
        "council": project.council,
        "zoning": project.zoning,
        "lot_dp": project.lot_dp,
        "project_type": project.project_type,
        "development_type": project.development_type,
        "gross_floor_area_m2": project.gross_floor_area_m2,
        "height_m": project.height_m,
        "storeys": project.storeys,
        "site_area_m2": project.site_area_m2,
        "is_heritage_area": project.is_heritage_area,
        "is_flood_zone": project.is_flood_zone,
        "is_bushfire_zone": project.is_bushfire_zone,
        "is_coastal": project.is_coastal,
        "prev_land_use": project.prev_land_use,
        "veh_movements_per_day": project.veh_movements_per_day,
        "near_noise_source": project.near_noise_source,
        "permits": [
            {"id": pa.id, "permit_type": pa.permit_type, "status": pa.status}
            for pa in project.permits
        ],
        "documents": [
            {"id": d.id, "doc_type": d.doc_type, "version": d.version}
            for d in project.documents
        ],
        "created_at": project.created_at.isoformat() if project.created_at else None,
        "updated_at": project.updated_at.isoformat() if project.updated_at else None,
    }


@router.put("/projects/{project_id}")
async def update_project(
    project_id: int, data: ProjectUpdate, db: AsyncSession = Depends(get_db)
):
    project = await crud.update_project(db, project_id, data.model_dump(exclude_none=True))
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"id": project.id, "name": project.name, "status": "updated"}


@router.delete("/projects/{project_id}")
async def delete_project(project_id: int, db: AsyncSession = Depends(get_db)):
    deleted = await crud.delete_project(db, project_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"status": "deleted"}

"""Async CRUD operations for all models."""

from datetime import datetime
from typing import Optional

from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .models import Document, PermitApplication, Project, RegulatoryUpdate


# ── Projects ─────────────────────────────────────────────────────────────────

async def create_project(db: AsyncSession, data: dict) -> Project:
    project = Project(**data)
    db.add(project)
    await db.flush()
    await db.refresh(project)
    return project


async def get_project(db: AsyncSession, project_id: int) -> Optional[Project]:
    result = await db.execute(
        select(Project)
        .options(selectinload(Project.permits), selectinload(Project.documents))
        .where(Project.id == project_id)
    )
    return result.scalar_one_or_none()


async def list_projects(db: AsyncSession, skip: int = 0, limit: int = 50) -> list[Project]:
    result = await db.execute(
        select(Project).order_by(Project.created_at.desc()).offset(skip).limit(limit)
    )
    return list(result.scalars().all())


async def update_project(db: AsyncSession, project_id: int, data: dict) -> Optional[Project]:
    await db.execute(
        update(Project).where(Project.id == project_id).values(**data)
    )
    return await get_project(db, project_id)


async def delete_project(db: AsyncSession, project_id: int) -> bool:
    result = await db.execute(delete(Project).where(Project.id == project_id))
    return result.rowcount > 0


# ── Permit Applications ──────────────────────────────────────────────────────

async def create_permit(db: AsyncSession, data: dict) -> PermitApplication:
    permit = PermitApplication(**data)
    db.add(permit)
    await db.flush()
    await db.refresh(permit)
    return permit


async def get_permit(db: AsyncSession, permit_id: int) -> Optional[PermitApplication]:
    result = await db.execute(
        select(PermitApplication).where(PermitApplication.id == permit_id)
    )
    return result.scalar_one_or_none()


async def list_permits_for_project(db: AsyncSession, project_id: int) -> list[PermitApplication]:
    result = await db.execute(
        select(PermitApplication)
        .where(PermitApplication.project_id == project_id)
        .order_by(PermitApplication.created_at)
    )
    return list(result.scalars().all())


async def update_permit(db: AsyncSession, permit_id: int, data: dict) -> Optional[PermitApplication]:
    # Append to status history if status changed
    if "status" in data:
        permit = await get_permit(db, permit_id)
        if permit:
            history = permit.status_history or []
            history.append({
                "from": permit.status,
                "to": data["status"],
                "changed_at": datetime.utcnow().isoformat(),
            })
            data["status_history"] = history

    await db.execute(
        update(PermitApplication).where(PermitApplication.id == permit_id).values(**data)
    )
    return await get_permit(db, permit_id)


async def get_active_permits_by_type(
    db: AsyncSession, permit_types: list[str], council: Optional[str] = None
) -> list[PermitApplication]:
    """Get active permits matching given types, optionally filtered by council."""
    stmt = (
        select(PermitApplication)
        .join(Project, Project.id == PermitApplication.project_id)
        .where(
            PermitApplication.status.notin_(["approved", "refused"]),
            PermitApplication.permit_type.in_(permit_types),
        )
    )
    if council:
        stmt = stmt.where(Project.council == council)
    result = await db.execute(stmt)
    return list(result.scalars().all())


# ── Documents ─────────────────────────────────────────────────────────────────

async def create_document(db: AsyncSession, data: dict) -> Document:
    doc = Document(**data)
    db.add(doc)
    await db.flush()
    await db.refresh(doc)
    return doc


async def get_document(db: AsyncSession, doc_id: int) -> Optional[Document]:
    result = await db.execute(select(Document).where(Document.id == doc_id))
    return result.scalar_one_or_none()


async def list_documents_for_project(db: AsyncSession, project_id: int) -> list[Document]:
    result = await db.execute(
        select(Document)
        .where(Document.project_id == project_id)
        .order_by(Document.generated_at.desc())
    )
    return list(result.scalars().all())


# ── Regulatory Updates ────────────────────────────────────────────────────────

async def create_regulatory_update(db: AsyncSession, data: dict) -> RegulatoryUpdate:
    update_record = RegulatoryUpdate(**data)
    db.add(update_record)
    await db.flush()
    await db.refresh(update_record)
    return update_record


async def list_regulatory_updates(
    db: AsyncSession, limit: int = 20, council: Optional[str] = None
) -> list[RegulatoryUpdate]:
    stmt = select(RegulatoryUpdate).order_by(RegulatoryUpdate.detected_at.desc()).limit(limit)
    if council:
        stmt = stmt.where(RegulatoryUpdate.council_name == council)
    result = await db.execute(stmt)
    return list(result.scalars().all())

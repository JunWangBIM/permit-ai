"""Document generation and management routes."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ...db.database import get_db
from ...db import crud
from ..services.doc_generator import DocGenerator
from ..services.permit_classifier import PermitClassifier, ProjectInput

router = APIRouter()


class GenerateRequest(BaseModel):
    doc_types: Optional[list[str]] = None  # None = generate all


@router.post("/projects/{project_id}/documents/generate")
async def generate_documents(
    project_id: int,
    request: GenerateRequest = GenerateRequest(),
    db: AsyncSession = Depends(get_db),
):
    """Generate permit application document package for a project."""
    project = await crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # First run assessment to know which permits are required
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
    required_permits = [p.type for p in assessment.required_permits]

    # Build project dict for doc generator
    project_dict = {
        "name": project.name,
        "address": project.address,
        "council": project.council,
        "zoning": project.zoning,
        "lot_dp": project.lot_dp,
        "project_type": project.project_type,
        "gfa_m2": project.gross_floor_area_m2,
        "height_m": project.height_m,
        "storeys": project.storeys,
        "site_area_m2": project.site_area_m2,
        "is_heritage": project.is_heritage_area,
        "is_bushfire": project.is_bushfire_zone,
        "is_flood": project.is_flood_zone,
    }

    generator = DocGenerator()
    package = await generator.generate_full_package(project_dict, required_permits)

    # Save document records to DB
    doc_records = []
    doc_type_map = {
        "see": "SEE",
        "cover_letter": "cover_letter",
        "basix_checklist": "basix_checklist",
        "lodgement_checklist": "lodgement_checklist",
    }

    for key, doc_type in doc_type_map.items():
        doc = await crud.create_document(db, {
            "project_id": project_id,
            "doc_type": doc_type,
            "content_markdown": package.get(f"{key}_markdown", ""),
            "content_docx_path": package.get(key, ""),
        })
        doc_records.append({
            "id": doc.id,
            "doc_type": doc.doc_type,
            "docx_path": doc.content_docx_path,
        })

    return {
        "project_id": project_id,
        "documents_generated": len(doc_records),
        "documents": doc_records,
        "required_permits": required_permits,
    }


@router.get("/projects/{project_id}/documents")
async def list_documents(project_id: int, db: AsyncSession = Depends(get_db)):
    docs = await crud.list_documents_for_project(db, project_id)
    return [
        {
            "id": d.id,
            "doc_type": d.doc_type,
            "version": d.version,
            "generated_at": d.generated_at.isoformat() if d.generated_at else None,
            "has_docx": bool(d.content_docx_path),
        }
        for d in docs
    ]


@router.get("/documents/{doc_id}/download")
async def download_document(doc_id: int, db: AsyncSession = Depends(get_db)):
    doc = await crud.get_document(db, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if doc.content_docx_path:
        return FileResponse(
            doc.content_docx_path,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename=doc.content_docx_path.split("/")[-1],
        )

    # Fall back to markdown as plain text
    if doc.content_markdown:
        from fastapi.responses import PlainTextResponse
        return PlainTextResponse(doc.content_markdown)

    raise HTTPException(status_code=404, detail="No file available for download")


@router.post("/documents/{doc_id}/regenerate")
async def regenerate_document(
    doc_id: int,
    instructions: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """Regenerate a document with optional new instructions."""
    doc = await crud.get_document(db, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    project = await crud.get_project(db, doc.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Parent project not found")

    project_dict = {
        "name": project.name,
        "address": project.address,
        "council": project.council,
        "zoning": project.zoning,
        "lot_dp": project.lot_dp,
        "project_type": project.project_type,
        "gfa_m2": project.gross_floor_area_m2,
        "height_m": project.height_m,
        "storeys": project.storeys,
        "site_area_m2": project.site_area_m2,
        "is_heritage": project.is_heritage_area,
        "is_bushfire": project.is_bushfire_zone,
        "is_flood": project.is_flood_zone,
        "description": instructions or "",
    }

    generator = DocGenerator()
    gen_map = {
        "SEE": generator.generate_see,
        "cover_letter": generator.generate_cover_letter,
        "basix_checklist": generator.generate_basix_checklist,
    }

    gen_func = gen_map.get(doc.doc_type)
    if not gen_func:
        raise HTTPException(status_code=422, detail=f"Cannot regenerate doc type: {doc.doc_type}")

    content = await gen_func(project_dict)

    safe_name = (project.address or "project").replace(" ", "_").replace("/", "-")[:30]
    docx_path = await generator.save_as_docx(content, f"{safe_name}_{doc.doc_type}_v{doc.version + 1}.docx")

    # Create new version
    new_doc = await crud.create_document(db, {
        "project_id": project.id,
        "doc_type": doc.doc_type,
        "content_markdown": content,
        "content_docx_path": str(docx_path),
        "version": doc.version + 1,
    })

    return {
        "id": new_doc.id,
        "doc_type": new_doc.doc_type,
        "version": new_doc.version,
        "docx_path": str(docx_path),
    }

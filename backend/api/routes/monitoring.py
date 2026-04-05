"""Monitoring routes — regulatory change detection."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ...db.database import get_db
from ...db import crud

router = APIRouter()


@router.post("/monitoring/check-now")
async def force_monitoring_check(db: AsyncSession = Depends(get_db)):
    """Force an immediate monitoring run of all targets."""
    from ...workers.monitor_worker import run_monitoring_cycle
    result = await run_monitoring_cycle()

    # Log any changes to DB
    for change in result.get("changes", []):
        await crud.create_regulatory_update(db, {
            "source_url": change["target"]["url"],
            "source_name": change["target"]["name"],
            "council_name": change["target"].get("council"),
            "change_type": change["target"].get("priority", "unknown"),
            "summary": change.get("summary", ""),
            "affected_permit_types": change["target"].get("affects_permits", []),
        })

    return result


@router.get("/monitoring/status")
async def monitoring_status():
    """Get monitoring health and configuration summary."""
    from ...workers.monitor_worker import MONITORING_TARGETS

    return {
        "total_targets": len(MONITORING_TARGETS),
        "daily_targets": len([t for t in MONITORING_TARGETS if t["schedule"] == "daily"]),
        "weekly_targets": len([t for t in MONITORING_TARGETS if t["schedule"] == "weekly"]),
        "targets": [
            {"name": t["name"], "schedule": t["schedule"], "priority": t["priority"]}
            for t in MONITORING_TARGETS
        ],
    }


@router.get("/monitoring/changes")
async def list_recent_changes(
    limit: int = 20, council: str = None, db: AsyncSession = Depends(get_db)
):
    """List recently detected regulatory changes."""
    updates = await crud.list_regulatory_updates(db, limit=limit, council=council)
    return [
        {
            "id": u.id,
            "source_name": u.source_name,
            "source_url": u.source_url,
            "council_name": u.council_name,
            "summary": u.summary,
            "affected_permit_types": u.affected_permit_types,
            "detected_at": u.detected_at.isoformat() if u.detected_at else None,
        }
        for u in updates
    ]

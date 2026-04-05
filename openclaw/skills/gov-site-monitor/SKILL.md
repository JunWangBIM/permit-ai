# NSW Gov Site Monitor — OpenClaw Skill

## What This Skill Does

Runs 24/7 on your server and monitors NSW government planning websites for regulatory
changes. When a change is detected, it:

1. Extracts and summarises what changed
2. Identifies which permit types are affected
3. Updates the Onyx knowledge base (triggers reindex)
4. Sends a push notification via Telegram with a plain-English summary
5. Flags which of your tracked projects are affected

## Installation

```bash
openclaw skills install gov-site-monitor

export ONYX_API_URL="http://your-onyx-instance:3000"
export ONYX_API_KEY="your-key"
export FIRECRAWL_API_KEY="your-key"
export TELEGRAM_BOT_TOKEN="your-bot-token"
export TELEGRAM_CHAT_ID="your-chat-id"
export DATABASE_URL="postgresql://..."
export REDIS_URL="redis://localhost:6379"
```

## Trigger Phrases

- "start monitoring" / "monitor NSW planning sites"
- "check for updates"
- "what changed in NSW planning this week?"
- "any Council DCP updates?"
- "show monitoring status"
- "add [URL] to monitoring"

## Commands

### `monitor start`
Starts the background monitoring daemon.

```
"start monitoring NSW government sites"
→ Monitoring started. Checking 23 sources daily.
  Priority: NSW Planning Portal, Legislation NSW, 8 Councils.
  Next check: Tonight 2:00 AM AEST
  You'll get a Telegram notification for any changes.
```

### `monitor status`
Shows current monitoring health and last check times.

### `monitor check now`
Forces an immediate check of all monitored URLs.

### `monitor add [url]`
Adds a new URL to the monitoring list.

```
"add monitoring for https://www.hornsby.nsw.gov.au/planning"
```

### `monitor history [days]`
Shows detected changes over the last N days.

```
"show me all planning changes in the last 14 days"
```

## Implementation

```python
# skill/gov_site_monitor.py

import os
import hashlib
import asyncio
import httpx
import json
from datetime import datetime, timedelta
from typing import Optional
import redis
from firecrawl import FirecrawlApp

FIRECRAWL_API_KEY = os.environ["FIRECRAWL_API_KEY"]
ONYX_API_URL = os.environ["ONYX_API_URL"]
ONYX_API_KEY = os.environ["ONYX_API_KEY"]
TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379")

redis_client = redis.from_url(REDIS_URL)
firecrawl = FirecrawlApp(api_key=FIRECRAWL_API_KEY)

# Monitoring targets with metadata
MONITORING_TARGETS = [
    # ── NSW State Level (daily) ──────────────────────────────────────────────
    {
        "url": "https://www.legislation.nsw.gov.au/view/whole/html/inforce/current/act-1979-203",
        "name": "EP&A Act 1979",
        "priority": "critical",
        "schedule": "daily",
        "affects_permits": ["DA", "CDC", "CC", "OC"],
        "onyx_document_set": "nsw_planning_law",
    },
    {
        "url": "https://www.planning.nsw.gov.au/policy-and-legislation/housing-and-property/sepp-housing-2021",
        "name": "SEPP Housing 2021",
        "priority": "high",
        "schedule": "daily",
        "affects_permits": ["CDC", "DA", "SEPP65"],
        "onyx_document_set": "nsw_planning_law",
    },
    {
        "url": "https://www.planning.nsw.gov.au/policy-and-legislation/exempt-and-complying-development",
        "name": "Exempt & Complying Development Codes",
        "priority": "high",
        "schedule": "daily",
        "affects_permits": ["CDC"],
        "onyx_document_set": "nsw_planning_law",
    },
    {
        "url": "https://www.basix.nsw.gov.au/information/about-basix.html",
        "name": "BASIX Requirements",
        "priority": "high",
        "schedule": "weekly",
        "affects_permits": ["BASIX"],
        "onyx_document_set": "nsw_planning_law",
    },
    {
        "url": "https://www.planningportal.nsw.gov.au/online-tools-and-resources/fees-calculator",
        "name": "NSW Planning Portal DA Fees",
        "priority": "medium",
        "schedule": "weekly",
        "affects_permits": ["DA"],
        "onyx_document_set": "nsw_planning_law",
    },
    # ── Council DCP/LEP Pages (weekly) ──────────────────────────────────────
    {
        "url": "https://www.cityofsydney.nsw.gov.au/planning-development/development-applications/development-control-plans",
        "name": "City of Sydney DCP",
        "priority": "high",
        "schedule": "weekly",
        "affects_permits": ["DA", "CDC"],
        "onyx_document_set": "council_dcps",
        "council": "City of Sydney",
    },
    {
        "url": "https://www.cityofparramatta.nsw.gov.au/planning-development/planning-rules/parramatta-dcp-2011",
        "name": "City of Parramatta DCP",
        "priority": "high",
        "schedule": "weekly",
        "affects_permits": ["DA", "CDC"],
        "onyx_document_set": "council_dcps",
        "council": "City of Parramatta",
    },
    {
        "url": "https://www.innerwest.nsw.gov.au/build/development-applications/development-control-plans",
        "name": "Inner West DCP",
        "priority": "high",
        "schedule": "weekly",
        "affects_permits": ["DA", "CDC"],
        "onyx_document_set": "council_dcps",
        "council": "Inner West",
    },
    {
        "url": "https://www.northernbeaches.nsw.gov.au/services/planning-and-building/development-applications/local-environmental-plan",
        "name": "Northern Beaches LEP",
        "priority": "high",
        "schedule": "weekly",
        "affects_permits": ["DA", "CDC"],
        "onyx_document_set": "council_dcps",
        "council": "Northern Beaches",
    },
    {
        "url": "https://www.cumberland.nsw.gov.au/planning-development/planning-policies/development-control-plans",
        "name": "Cumberland DCP",
        "priority": "high",
        "schedule": "weekly",
        "affects_permits": ["DA", "CDC"],
        "onyx_document_set": "council_dcps",
        "council": "Cumberland",
    },
]

def _content_hash(content: str) -> str:
    """SHA256 hash of page content for change detection."""
    return hashlib.sha256(content.encode()).hexdigest()

def _get_stored_hash(url: str) -> Optional[str]:
    """Get previously stored content hash from Redis."""
    key = f"monitor:hash:{hashlib.md5(url.encode()).hexdigest()}"
    val = redis_client.get(key)
    return val.decode() if val else None

def _store_hash(url: str, content_hash: str, content: str):
    """Store content hash and snapshot in Redis."""
    key_hash = f"monitor:hash:{hashlib.md5(url.encode()).hexdigest()}"
    key_content = f"monitor:content:{hashlib.md5(url.encode()).hexdigest()}"
    redis_client.set(key_hash, content_hash)
    redis_client.set(key_content, content, ex=60*60*24*30)  # 30 day TTL

def _get_stored_content(url: str) -> Optional[str]:
    key = f"monitor:content:{hashlib.md5(url.encode()).hexdigest()}"
    val = redis_client.get(key)
    return val.decode() if val else None

async def scrape_target(target: dict) -> dict:
    """Scrape a monitoring target and return structured content."""
    try:
        result = firecrawl.scrape_url(
            target["url"],
            params={
                "formats": ["markdown"],
                "onlyMainContent": True,
                "timeout": 30000,
            }
        )
        content = result.get("markdown", "")
        return {"success": True, "content": content, "url": target["url"]}
    except Exception as e:
        return {"success": False, "error": str(e), "url": target["url"]}

async def detect_change(target: dict, new_content: str) -> Optional[dict]:
    """Compare new content with stored hash. Return change summary if changed."""
    new_hash = _content_hash(new_content)
    old_hash = _get_stored_hash(target["url"])
    
    if old_hash is None:
        # First time seeing this URL — store and move on
        _store_hash(target["url"], new_hash, new_content)
        return None
    
    if new_hash == old_hash:
        return None  # No change
    
    # Change detected! Get old content for diff
    old_content = _get_stored_content(target["url"])
    
    # Use Claude to summarise the change
    change_summary = await _summarise_change(
        target["name"],
        old_content or "(not available)",
        new_content,
        target["affects_permits"]
    )
    
    # Store new content
    _store_hash(target["url"], new_hash, new_content)
    
    return {
        "target": target,
        "detected_at": datetime.utcnow().isoformat(),
        "summary": change_summary,
        "old_hash": old_hash,
        "new_hash": new_hash,
    }

async def _summarise_change(source_name: str, old_content: str, new_content: str,
                             affects_permits: list) -> str:
    """Use Claude via Anthropic API to summarise what changed."""
    import anthropic
    
    client = anthropic.Anthropic()
    
    # Truncate to avoid token limits
    old_snippet = old_content[:3000] if old_content else "(not available)"
    new_snippet = new_content[:3000]
    
    prompt = f"""You are an expert NSW planning consultant. 

A government planning document has changed: **{source_name}**

This document affects the following permit types: {', '.join(affects_permits)}

OLD CONTENT (excerpt):
{old_snippet}

NEW CONTENT (excerpt):
{new_snippet}

Please provide:
1. A 2-3 sentence plain-English summary of what changed
2. Whether this is a major change (new requirements, removed pathways) or minor (formatting, clarification)
3. What action, if any, permit applicants should take

Be concise and practical. Write for a builder or developer, not a lawyer."""

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=400,
        messages=[{"role": "user", "content": prompt}]
    )
    
    return message.content[0].text

async def notify_telegram(change: dict):
    """Send Telegram notification about detected change."""
    target = change["target"]
    summary = change["summary"]
    
    emoji = "🚨" if target["priority"] == "critical" else "⚠️" if target["priority"] == "high" else "ℹ️"
    
    message = f"""{emoji} **NSW Planning Update Detected**

📄 **Source:** {target['name']}
🔗 {target['url']}
🕐 {change['detected_at'][:16]} UTC

**What changed:**
{summary}

**Affects permits:** {', '.join(target['affects_permits'])}

_Onyx knowledge base is being updated automatically._"""
    
    async with httpx.AsyncClient() as client:
        await client.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json={
                "chat_id": TELEGRAM_CHAT_ID,
                "text": message,
                "parse_mode": "Markdown",
            }
        )

async def trigger_onyx_reindex(target: dict, new_content: str):
    """Push updated content to Onyx for reindexing."""
    async with httpx.AsyncClient() as client:
        await client.post(
            f"{ONYX_API_URL}/api/connector/web/upload",
            headers={"Authorization": f"Bearer {ONYX_API_KEY}"},
            json={
                "url": target["url"],
                "name": target["name"],
                "document_set": target["onyx_document_set"],
                "content": new_content,
            },
            timeout=60,
        )

async def run_monitoring_cycle(targets: list = None):
    """Main monitoring loop — check all targets and process changes."""
    targets = targets or MONITORING_TARGETS
    changes_detected = []
    errors = []
    
    for target in targets:
        result = await scrape_target(target)
        
        if not result["success"]:
            errors.append({"target": target["name"], "error": result["error"]})
            continue
        
        change = await detect_change(target, result["content"])
        
        if change:
            changes_detected.append(change)
            # Fire and forget — don't block monitoring loop
            asyncio.create_task(notify_telegram(change))
            asyncio.create_task(trigger_onyx_reindex(target, result["content"]))
    
    return {
        "checked": len(targets),
        "changes_detected": len(changes_detected),
        "errors": len(errors),
        "changes": changes_detected,
        "checked_at": datetime.utcnow().isoformat(),
    }

async def check_specific_projects_affected(change: dict, db_session) -> list:
    """
    Cross-reference a detected change against active projects to see which are affected.
    Returns list of project IDs and owners to notify.
    """
    affected = []
    affected_permit_types = change["target"]["affects_permits"]
    affected_council = change["target"].get("council")
    
    # Query DB for projects with matching council and permit types in flight
    # (pseudo-code — implement with actual ORM)
    projects = await db_session.execute("""
        SELECT p.id, p.name, p.owner_telegram_id, pa.permit_type
        FROM projects p
        JOIN permit_applications pa ON pa.project_id = p.id
        WHERE pa.status NOT IN ('approved', 'refused')
        AND pa.permit_type = ANY(:permit_types)
        AND (:council IS NULL OR p.council = :council)
    """, {"permit_types": affected_permit_types, "council": affected_council})
    
    for row in projects:
        affected.append({
            "project_id": row.id,
            "project_name": row.name,
            "owner_telegram_id": row.owner_telegram_id,
            "affected_permit": row.permit_type,
        })
    
    return affected
```

## Scheduler Configuration

```python
# workers/scheduler.py
# Uses APScheduler (pip install apscheduler)

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from .gov_site_monitor import run_monitoring_cycle, MONITORING_TARGETS

scheduler = AsyncIOScheduler()

# Daily checks — state-level legislation (2 AM AEST)
daily_targets = [t for t in MONITORING_TARGETS if t["schedule"] == "daily"]
scheduler.add_job(
    run_monitoring_cycle,
    "cron",
    hour=16,  # 16:00 UTC = 2:00 AM AEST (UTC+10)
    minute=0,
    args=[daily_targets],
    id="daily_monitor",
)

# Weekly checks — Council DCPs (Sunday 3 AM AEST)
weekly_targets = [t for t in MONITORING_TARGETS if t["schedule"] == "weekly"]
scheduler.add_job(
    run_monitoring_cycle,
    "cron",
    day_of_week="sun",
    hour=17,  # 17:00 UTC = 3:00 AM AEST
    minute=0,
    args=[weekly_targets],
    id="weekly_monitor",
)

scheduler.start()
```

## Telegram Message Examples

**Change detected (high priority):**
```
⚠️ NSW Planning Update Detected

📄 Source: City of Parramatta DCP
🔗 https://www.cityofparramatta.nsw.gov.au/...
🕐 2026-04-05 14:00 UTC

What changed:
The DCP has been amended to increase minimum lot size for 
dual occupancy in R2 Low Density zones from 500m² to 600m². 
This is a significant change affecting dual occupancy applications.
Existing DAs lodged before this date should not be affected.

Affects permits: DA, CDC

Onyx knowledge base is being updated automatically.
```

**Weekly summary (no changes):**
```
✅ Weekly Monitoring Summary — 6 Apr 2026

Checked 23 NSW planning sources. No changes detected.
Last significant update: 28 Mar 2026 (SEPP Housing 2021)

Active projects monitored: 4
Pending DAs: 2 | Pending CDCs: 1 | Pending CCs: 1
```

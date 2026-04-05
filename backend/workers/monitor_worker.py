"""Government site monitoring worker — detects regulatory changes."""

import asyncio
import hashlib
import os
from datetime import datetime
from typing import Optional

import httpx

FIRECRAWL_API_KEY = os.environ.get("FIRECRAWL_API_KEY", "")
FIRECRAWL_BASE_URL = "https://api.firecrawl.dev/v1"
ONYX_API_URL = os.environ.get("ONYX_API_URL", "http://localhost:3000")
ONYX_API_KEY = os.environ.get("ONYX_API_KEY", "")
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379")

# In-memory hash store fallback (use Redis in production)
_hash_store: dict[str, str] = {}
_content_store: dict[str, str] = {}

# Try to use Redis if available
try:
    import redis
    redis_client = redis.from_url(REDIS_URL)
    redis_client.ping()
    USE_REDIS = True
except Exception:
    USE_REDIS = False

MONITORING_TARGETS = [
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
    return hashlib.sha256(content.encode()).hexdigest()


def _get_stored_hash(url: str) -> Optional[str]:
    key = hashlib.md5(url.encode()).hexdigest()
    if USE_REDIS:
        val = redis_client.get(f"monitor:hash:{key}")
        return val.decode() if val else None
    return _hash_store.get(key)


def _store_hash(url: str, content_hash: str, content: str):
    key = hashlib.md5(url.encode()).hexdigest()
    if USE_REDIS:
        redis_client.set(f"monitor:hash:{key}", content_hash)
        redis_client.set(f"monitor:content:{key}", content, ex=60 * 60 * 24 * 30)
    else:
        _hash_store[key] = content_hash
        _content_store[key] = content


def _get_stored_content(url: str) -> Optional[str]:
    key = hashlib.md5(url.encode()).hexdigest()
    if USE_REDIS:
        val = redis_client.get(f"monitor:content:{key}")
        return val.decode() if val else None
    return _content_store.get(key)


async def scrape_target(target: dict) -> dict:
    """Scrape a monitoring target via Firecrawl."""
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                f"{FIRECRAWL_BASE_URL}/scrape",
                headers={
                    "Authorization": f"Bearer {FIRECRAWL_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "url": target["url"],
                    "formats": ["markdown"],
                    "onlyMainContent": True,
                    "timeout": 30000,
                },
            )
            response.raise_for_status()
            data = response.json().get("data", {})
            content = data.get("markdown", "")
            return {"success": True, "content": content, "url": target["url"]}
    except Exception as e:
        return {"success": False, "error": str(e), "url": target["url"]}


async def _summarise_change(
    source_name: str, old_content: str, new_content: str, affects_permits: list
) -> str:
    """Use LLM (Ollama or Claude) to summarise what changed."""
    from backend.api.services.llm_client import LLMClient

    llm = LLMClient()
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
2. Whether this is a major change or minor
3. What action permit applicants should take

Be concise and practical. Write for a builder or developer."""

    try:
        return await llm.generate(prompt, max_tokens=400)
    except Exception as e:
        return f"Change detected but unable to summarise: {e}"


async def detect_change(target: dict, new_content: str) -> Optional[dict]:
    """Compare new content with stored hash. Return change details if changed."""
    new_hash = _content_hash(new_content)
    old_hash = _get_stored_hash(target["url"])

    if old_hash is None:
        _store_hash(target["url"], new_hash, new_content)
        return None

    if new_hash == old_hash:
        return None

    old_content = _get_stored_content(target["url"])
    change_summary = await _summarise_change(
        target["name"], old_content or "", new_content, target["affects_permits"]
    )

    _store_hash(target["url"], new_hash, new_content)

    return {
        "target": target,
        "detected_at": datetime.utcnow().isoformat(),
        "summary": change_summary,
        "old_hash": old_hash,
        "new_hash": new_hash,
    }


async def notify_telegram(change: dict):
    """Send Telegram notification about a detected change."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return

    target = change["target"]
    summary = change["summary"]
    emoji = {"critical": "\U0001f6a8", "high": "\u26a0\ufe0f"}.get(
        target["priority"], "\u2139\ufe0f"
    )

    message = (
        f"{emoji} **NSW Planning Update Detected**\n\n"
        f"Source: {target['name']}\n"
        f"{target['url']}\n"
        f"Detected: {change['detected_at'][:16]} UTC\n\n"
        f"What changed:\n{summary}\n\n"
        f"Affects permits: {', '.join(target['affects_permits'])}\n\n"
        f"_Onyx knowledge base is being updated automatically._"
    )

    async with httpx.AsyncClient() as client:
        await client.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json={
                "chat_id": TELEGRAM_CHAT_ID,
                "text": message,
                "parse_mode": "Markdown",
            },
        )


async def trigger_onyx_reindex(target: dict, new_content: str):
    """Push updated content to Onyx for reindexing."""
    if not ONYX_API_KEY:
        return

    headers = {"Authorization": f"Bearer {ONYX_API_KEY}"}
    async with httpx.AsyncClient(timeout=60) as client:
        await client.post(
            f"{ONYX_API_URL}/api/connector/web/upload",
            headers=headers,
            json={
                "url": target["url"],
                "name": target["name"],
                "document_set": target["onyx_document_set"],
                "content": new_content,
            },
        )


async def run_monitoring_cycle(targets: list = None) -> dict:
    """Main monitoring loop — check all targets and process changes."""
    targets = targets or MONITORING_TARGETS
    changes_detected = []
    errors = []

    for target in targets:
        result = await scrape_target(target)

        if not result["success"]:
            errors.append({"target": target["name"], "error": result.get("error", "")})
            continue

        change = await detect_change(target, result["content"])

        if change:
            changes_detected.append(change)
            asyncio.create_task(notify_telegram(change))
            asyncio.create_task(trigger_onyx_reindex(target, result["content"]))

        # Rate limit: 1 request/second per domain
        await asyncio.sleep(1)

    return {
        "checked": len(targets),
        "changes_detected": len(changes_detected),
        "errors": len(errors),
        "changes": changes_detected,
        "error_details": errors,
        "checked_at": datetime.utcnow().isoformat(),
    }

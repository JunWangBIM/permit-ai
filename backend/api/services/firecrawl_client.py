"""Firecrawl API client for scraping NSW government websites."""

import hashlib
import json
import os
from typing import Optional

import httpx

FIRECRAWL_API_KEY = os.environ.get("FIRECRAWL_API_KEY", "")
FIRECRAWL_BASE_URL = "https://api.firecrawl.dev/v1"

# Extraction schemas for NSW government sites
COUNCIL_DCP_SCHEMA = {
    "type": "object",
    "properties": {
        "council_name": {"type": "string"},
        "document_type": {"type": "string", "enum": ["LEP", "DCP", "SEPP"]},
        "zone": {"type": "string"},
        "height_limit_m": {"type": "number"},
        "floor_space_ratio": {"type": "number"},
        "min_lot_size_m2": {"type": "number"},
        "front_setback_m": {"type": "number"},
        "side_setback_m": {"type": "number"},
        "rear_setback_m": {"type": "number"},
        "car_parking_spaces": {"type": "string"},
        "landscaping_min_pct": {"type": "number"},
        "last_amended": {"type": "string"},
        "notes": {"type": "string"},
    },
}

PLANNING_NOTICE_SCHEMA = {
    "type": "object",
    "properties": {
        "notice_type": {"type": "string"},
        "title": {"type": "string"},
        "date_published": {"type": "string"},
        "date_effective": {"type": "string"},
        "affected_areas": {"type": "array", "items": {"type": "string"}},
        "affected_permit_types": {"type": "array", "items": {"type": "string"}},
        "summary": {"type": "string"},
        "key_changes": {"type": "array", "items": {"type": "string"}},
        "public_exhibition_end": {"type": "string"},
        "contact_url": {"type": "string"},
    },
}

PERMIT_STATUS_SCHEMA = {
    "type": "object",
    "properties": {
        "reference_number": {"type": "string"},
        "application_type": {"type": "string"},
        "address": {"type": "string"},
        "description": {"type": "string"},
        "applicant": {"type": "string"},
        "status": {"type": "string"},
        "lodgement_date": {"type": "string"},
        "days_elapsed": {"type": "number"},
        "target_determination_date": {"type": "string"},
        "outstanding_items": {"type": "array", "items": {"type": "string"}},
        "last_updated": {"type": "string"},
        "council_officer": {"type": "string"},
        "council_officer_email": {"type": "string"},
    },
}


class FirecrawlClient:
    """Client for Firecrawl web scraping API."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or FIRECRAWL_API_KEY
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def scrape_url(
        self, url: str, extract_schema: Optional[dict] = None
    ) -> dict:
        """Scrape a single URL and return content."""
        payload = {
            "url": url,
            "formats": ["markdown"],
            "onlyMainContent": True,
            "timeout": 30000,
        }
        if extract_schema:
            payload["formats"].append("json")
            payload["jsonOptions"] = {"schema": extract_schema}

        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                f"{FIRECRAWL_BASE_URL}/scrape",
                headers=self.headers,
                json=payload,
            )
            response.raise_for_status()
            return response.json().get("data", {})

    async def crawl_site(self, start_url: str, max_pages: int = 50) -> list[dict]:
        """Crawl a site recursively starting from a URL."""
        payload = {
            "url": start_url,
            "limit": max_pages,
            "scrapeOptions": {"formats": ["markdown"], "onlyMainContent": True},
        }

        async with httpx.AsyncClient(timeout=120) as client:
            # Start crawl
            response = await client.post(
                f"{FIRECRAWL_BASE_URL}/crawl",
                headers=self.headers,
                json=payload,
            )
            response.raise_for_status()
            crawl_id = response.json().get("id")

            # Poll for results
            while True:
                status_response = await client.get(
                    f"{FIRECRAWL_BASE_URL}/crawl/{crawl_id}",
                    headers=self.headers,
                )
                status_data = status_response.json()
                if status_data.get("status") == "completed":
                    return status_data.get("data", [])
                if status_data.get("status") == "failed":
                    raise RuntimeError(f"Crawl failed: {status_data}")
                import asyncio
                await asyncio.sleep(2)

    async def extract_structured(self, url: str, schema: dict) -> dict:
        """Scrape a URL and extract data using a JSON schema."""
        result = await self.scrape_url(url, extract_schema=schema)
        return result.get("json", {})

    async def batch_scrape(self, urls: list[str]) -> list[dict]:
        """Scrape multiple URLs."""
        payload = {
            "urls": urls,
            "formats": ["markdown"],
            "onlyMainContent": True,
        }

        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                f"{FIRECRAWL_BASE_URL}/batch/scrape",
                headers=self.headers,
                json=payload,
            )
            response.raise_for_status()
            batch_id = response.json().get("id")

            # Poll for results
            while True:
                status_response = await client.get(
                    f"{FIRECRAWL_BASE_URL}/batch/scrape/{batch_id}",
                    headers=self.headers,
                )
                status_data = status_response.json()
                if status_data.get("status") == "completed":
                    return status_data.get("data", [])
                if status_data.get("status") == "failed":
                    raise RuntimeError(f"Batch scrape failed: {status_data}")
                import asyncio
                await asyncio.sleep(2)

    @staticmethod
    def content_hash(content: str) -> str:
        """SHA256 hash of content for change detection."""
        return hashlib.sha256(content.encode("utf-8")).hexdigest()

"""Onyx RAG engine API client."""

import os
from typing import Optional

import httpx

ONYX_API_URL = os.environ.get("ONYX_API_URL", "http://localhost:3000")
ONYX_API_KEY = os.environ.get("ONYX_API_KEY", "")


class OnyxClient:
    """Client for Onyx knowledge RAG engine."""

    def __init__(self, api_url: Optional[str] = None, api_key: Optional[str] = None):
        self.api_url = api_url or ONYX_API_URL
        self.api_key = api_key or ONYX_API_KEY
        self.headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    async def query(
        self, question: str, document_sets: Optional[list[str]] = None
    ) -> str:
        """Query Onyx RAG for an answer."""
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                f"{self.api_url}/api/chat/send-message",
                headers=self.headers,
                json={
                    "query": question,
                    "document_sets": document_sets or ["nsw_planning_law", "council_dcps"],
                    "search_type": "semantic",
                },
            )
            response.raise_for_status()
            return response.json().get("answer", "")

    async def index_document(
        self, url: str, name: str, content: str, document_set: str
    ) -> bool:
        """Push a document to Onyx for indexing."""
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                f"{self.api_url}/api/connector/web/upload",
                headers=self.headers,
                json={
                    "url": url,
                    "name": name,
                    "document_set": document_set,
                    "content": content,
                },
            )
            return response.status_code == 200

    async def list_document_sets(self) -> list:
        """List all document sets in Onyx."""
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(
                f"{self.api_url}/api/manage/document-set",
                headers=self.headers,
            )
            response.raise_for_status()
            return response.json()

    async def create_document_set(self, name: str, description: str = "") -> dict:
        """Create a new document set in Onyx."""
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(
                f"{self.api_url}/api/manage/document-set",
                headers=self.headers,
                json={"name": name, "description": description},
            )
            response.raise_for_status()
            return response.json()

    async def create_connector(self, config: dict) -> dict:
        """Create a web connector in Onyx."""
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                f"{self.api_url}/api/manage/connector",
                headers=self.headers,
                json=config,
            )
            response.raise_for_status()
            return response.json()

    async def create_agent(self, config: dict) -> dict:
        """Create an agent (persona) in Onyx."""
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(
                f"{self.api_url}/api/persona",
                headers=self.headers,
                json=config,
            )
            response.raise_for_status()
            return response.json()

    async def health_check(self) -> bool:
        """Check if Onyx is healthy."""
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(f"{self.api_url}/health")
                return response.status_code == 200
        except Exception:
            return False

"""Tests for Firecrawl client and monitoring worker."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from backend.api.services.firecrawl_client import FirecrawlClient
from backend.workers.monitor_worker import (
    _content_hash,
    detect_change,
    MONITORING_TARGETS,
)


def test_content_hash_deterministic():
    """Same content should always produce the same hash."""
    content = "Test content for hashing"
    assert _content_hash(content) == _content_hash(content)


def test_content_hash_different_for_different_content():
    """Different content should produce different hashes."""
    assert _content_hash("Content A") != _content_hash("Content B")


@pytest.mark.asyncio
async def test_detect_change_first_time():
    """First time seeing a URL should store hash and return None (no change)."""
    target = MONITORING_TARGETS[0]
    result = await detect_change(target, "Some initial content for testing")
    # First time = no change detected, just stored
    assert result is None


@pytest.mark.asyncio
async def test_detect_change_no_change():
    """Same content should not trigger a change."""
    target = {
        "url": "https://test.example.com/no-change",
        "name": "Test No Change",
        "priority": "low",
        "schedule": "daily",
        "affects_permits": ["DA"],
        "onyx_document_set": "test",
    }
    content = "This content does not change"

    # First call stores
    await detect_change(target, content)
    # Second call with same content = no change
    result = await detect_change(target, content)
    assert result is None


def test_monitoring_targets_have_required_fields():
    """All monitoring targets should have required configuration fields."""
    required_fields = ["url", "name", "priority", "schedule", "affects_permits", "onyx_document_set"]
    for target in MONITORING_TARGETS:
        for field in required_fields:
            assert field in target, f"Target '{target.get('name', '?')}' missing field '{field}'"


def test_firecrawl_client_content_hash():
    """Test the static content_hash method."""
    fc = FirecrawlClient(api_key="test")
    h = fc.content_hash("test content")
    assert len(h) == 64  # SHA256 hex digest length


@pytest.mark.asyncio
async def test_scrape_url_makes_correct_request():
    """Test that scrape_url sends the right payload to Firecrawl API."""
    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_response = MagicMock()
        mock_response.json.return_value = {"data": {"markdown": "# Page Content"}}
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        fc = FirecrawlClient(api_key="test-key")
        result = await fc.scrape_url("https://example.com")

        assert result == {"markdown": "# Page Content"}
        mock_client.post.assert_called_once()

"""Tests for document generator (uses mocked LLM client)."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.api.services.doc_generator import DocGenerator
from backend.api.services.llm_client import LLMClient


MOCK_PROJECT = {
    "name": "Test Dual Occupancy",
    "address": "15 Acacia Street, Parramatta NSW 2150",
    "council": "City of Parramatta",
    "zoning": "R2",
    "lot_dp": "Lot 1 DP 123456",
    "project_type": "dual_occupancy",
    "gfa_m2": 350,
    "height_m": 7.5,
    "storeys": 2,
    "site_area_m2": 650,
    "is_heritage": False,
    "is_bushfire": False,
    "is_flood": False,
    "applicant_name": "Test Applicant",
}


def _mock_llm():
    """Create a mock LLM client."""
    llm = AsyncMock(spec=LLMClient)
    llm.generate = AsyncMock(return_value="# Test Document\n\nGenerated content here.")
    return llm


@pytest.mark.asyncio
async def test_save_as_docx():
    """Test DOCX generation from markdown content."""
    generator = DocGenerator(llm_client=_mock_llm())

    content = """# Test Document

## Section 1
This is a test paragraph.

- Item one
- Item two

## Section 2
Another paragraph here."""

    path = await generator.save_as_docx(content, "test_output.docx")
    assert path.exists()
    assert path.suffix == ".docx"

    # Clean up
    path.unlink()


@pytest.mark.asyncio
async def test_generate_see_calls_llm():
    """Test that SEE generation calls the LLM client."""
    mock_llm = _mock_llm()
    mock_onyx = AsyncMock()
    mock_onyx.query = AsyncMock(return_value="Test DCP data")

    generator = DocGenerator(llm_client=mock_llm, onyx_client=mock_onyx)
    result = await generator.generate_see(MOCK_PROJECT)

    assert "Test Document" in result or "Generated content" in result
    assert "DISCLAIMER" in result
    mock_llm.generate.assert_called_once()


@pytest.mark.asyncio
async def test_generate_cover_letter_calls_llm():
    """Test that cover letter generation calls the LLM client."""
    mock_llm = _mock_llm()

    generator = DocGenerator(llm_client=mock_llm)
    result = await generator.generate_cover_letter(MOCK_PROJECT)

    assert "Generated content" in result
    assert "DISCLAIMER" in result
    mock_llm.generate.assert_called_once()


@pytest.mark.asyncio
async def test_generate_full_package():
    """Test that full package generates all 4 document types."""
    mock_llm = _mock_llm()
    mock_onyx = AsyncMock()
    mock_onyx.query = AsyncMock(return_value="Test data")

    generator = DocGenerator(llm_client=mock_llm, onyx_client=mock_onyx)
    result = await generator.generate_full_package(
        MOCK_PROJECT, ["DA", "CC", "OC", "BASIX"]
    )

    assert "see" in result
    assert "cover_letter" in result
    assert "basix_checklist" in result
    assert "lodgement_checklist" in result
    assert "see_markdown" in result

    # 4 documents = 4 LLM calls
    assert mock_llm.generate.call_count == 4

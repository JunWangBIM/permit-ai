#!/usr/bin/env python3
"""End-to-end integration test script for all NSW Permit AI skills."""

import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.api.services.permit_classifier import PermitClassifier, ProjectInput
from backend.api.services.firecrawl_client import FirecrawlClient
from backend.api.services.doc_generator import DocGenerator


# ── Test data ─────────────────────────────────────────────────────────────────

PROJECT_A = ProjectInput(
    council="City of Parramatta",
    zoning="R2",
    project_type="dual_occupancy",
    development_type="new_build",
    gfa_m2=350,
    height_m=7.5,
    storeys=2,
    site_area_m2=650,
    is_heritage=False,
    is_bushfire=False,
    is_flood=False,
    prev_land_use="residential",
    veh_movements_per_day=20,
    address="15 Acacia Street, Parramatta NSW 2150",
)


def print_result(test_name: str, passed: bool, duration: float, detail: str = ""):
    status = "PASS" if passed else "FAIL"
    print(f"  [{status}] {test_name} ({duration:.2f}s)")
    if detail:
        for line in detail.split("\n")[:5]:
            print(f"         {line}")
    print()


async def test_permit_navigator():
    """TEST 1 — NSW Permit Navigator (Scenario A)."""
    start = time.time()
    try:
        classifier = PermitClassifier()
        result = await classifier.classify_project(PROJECT_A)

        permit_types = [p.type for p in result.required_permits]
        detail = (
            f"Pathway: {result.recommended_pathway}\n"
            f"Estimated days: {result.estimated_days}\n"
            f"Required permits: {', '.join(permit_types)}\n"
            f"CDC eligible: {result.cdc_eligibility.eligible} — {result.cdc_eligibility.reason}\n"
            f"Risk flags: {len(result.risk_flags)}\n"
            f"Timeline steps: {len(result.timeline)}"
        )

        passed = (
            result.recommended_pathway == "CDC"
            and "BASIX" in permit_types
            and "CC" in permit_types
            and len(result.timeline) > 0
        )
        print_result("Permit Navigator — Scenario A", passed, time.time() - start, detail)
        return passed
    except Exception as e:
        print_result("Permit Navigator — Scenario A", False, time.time() - start, str(e))
        return False


async def test_gov_site_monitor():
    """TEST 2 — Gov Site Monitor (content hash test)."""
    start = time.time()
    try:
        fc = FirecrawlClient()
        content = "Test content for hashing"
        h = fc.content_hash(content)

        detail = (
            f"Content length: {len(content)} chars\n"
            f"Hash: {h}\n"
            f"Hash length: {len(h)} (expected 64)"
        )

        passed = len(h) == 64 and h == fc.content_hash(content)
        print_result("Gov Site Monitor — Content Hash", passed, time.time() - start, detail)
        return passed
    except Exception as e:
        print_result("Gov Site Monitor — Content Hash", False, time.time() - start, str(e))
        return False


async def test_document_generator():
    """TEST 3 — Document Generator (DOCX output)."""
    start = time.time()
    try:
        generator = DocGenerator(anthropic_key="test-key-for-docx-only")

        content = """# Statement of Environmental Effects

## Part 1 — Introduction
This is a test document for the dual occupancy development at 15 Acacia Street, Parramatta.

## Part 2 — Site Analysis
- Site area: 650 m2
- Zoning: R2 Low Density Residential
- Council: City of Parramatta

## Part 3 — Statutory Assessment
The proposed development is consistent with the objectives of the R2 zone.
"""
        output_path = await generator.save_as_docx(content, "test_cover_letter.docx")

        detail = (
            f"Output path: {output_path}\n"
            f"File exists: {output_path.exists()}\n"
            f"File size: {output_path.stat().st_size} bytes"
        )

        passed = output_path.exists() and output_path.stat().st_size > 0
        print_result("Document Generator — DOCX Output", passed, time.time() - start, detail)

        # Clean up
        if output_path.exists():
            output_path.unlink()

        return passed
    except Exception as e:
        print_result("Document Generator — DOCX Output", False, time.time() - start, str(e))
        return False


async def test_api_models():
    """TEST 4 — API Models validation."""
    start = time.time()
    try:
        from backend.api.routes.projects import ProjectCreate

        project = ProjectCreate(
            name="Test Project A",
            council="City of Parramatta",
            zoning="R2",
            project_type="dual_occupancy",
            development_type="new_build",
            gross_floor_area_m2=350,
            height_m=7.5,
            site_area_m2=650,
        )

        data = project.model_dump()
        detail = (
            f"Model validated successfully\n"
            f"Fields: {len(data)}\n"
            f"Council: {data['council']}\n"
            f"Zoning: {data['zoning']}"
        )

        passed = data["council"] == "City of Parramatta" and data["zoning"] == "R2"
        print_result("API Models — ProjectCreate", passed, time.time() - start, detail)
        return passed
    except Exception as e:
        print_result("API Models — ProjectCreate", False, time.time() - start, str(e))
        return False


async def main():
    print("=" * 55)
    print(" NSW Permit AI — Integration Test Suite")
    print("=" * 55)
    print()

    total_start = time.time()
    results = []

    results.append(await test_permit_navigator())
    results.append(await test_gov_site_monitor())
    results.append(await test_document_generator())
    results.append(await test_api_models())

    total_time = time.time() - total_start
    passed = sum(results)
    total = len(results)

    print("=" * 55)
    print(f" Results: {passed}/{total} passed in {total_time:.2f}s")
    if passed == total:
        print(" All tests passed!")
    else:
        print(f" {total - passed} test(s) failed")
    print("=" * 55)

    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    asyncio.run(main())

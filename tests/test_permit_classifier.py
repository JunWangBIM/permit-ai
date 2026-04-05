"""Tests for NSW Permit Classifier using the 4 test scenarios from CLAUDE.md."""

import asyncio
import pytest
from backend.api.services.permit_classifier import PermitClassifier, ProjectInput


@pytest.fixture
def classifier():
    return PermitClassifier()


# Scenario A: Dual-occupancy in Parramatta, R2 zoning, 650m2 lot, no heritage/flood
SCENARIO_A = ProjectInput(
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
)

# Scenario B: 6-storey mixed-use in Surry Hills, heritage conservation area, SEPP 65
SCENARIO_B = ProjectInput(
    council="City of Sydney",
    zoning="B2",
    project_type="residential_flat",
    development_type="new_build",
    gfa_m2=3500,
    height_m=21,
    storeys=6,
    site_area_m2=800,
    is_heritage=True,
    is_bushfire=False,
    is_flood=False,
    prev_land_use="commercial",
    veh_movements_per_day=150,
    near_noise_source=True,
)

# Scenario C: Commercial fitout change-of-use in Westmead, near arterial road
SCENARIO_C = ProjectInput(
    council="City of Parramatta",
    zoning="B4",
    project_type="commercial",
    development_type="change_of_use",
    gfa_m2=500,
    height_m=4,
    storeys=1,
    site_area_m2=400,
    is_heritage=False,
    is_bushfire=False,
    is_flood=False,
    prev_land_use="commercial",
    veh_movements_per_day=50,
    near_noise_source=True,
)

# Scenario D: Granny flat in Northern Beaches, bushfire prone land
SCENARIO_D = ProjectInput(
    council="Northern Beaches",
    zoning="R2",
    project_type="secondary_dwelling",
    development_type="new_build",
    gfa_m2=60,
    height_m=3.5,
    storeys=1,
    site_area_m2=700,
    is_heritage=False,
    is_bushfire=True,
    is_flood=False,
    prev_land_use="residential",
    veh_movements_per_day=5,
)


@pytest.mark.asyncio
async def test_scenario_a_dual_occupancy_parramatta(classifier):
    """Scenario A: Standard dual-occ in Parramatta — should get CDC pathway."""
    result = await classifier.classify_project(SCENARIO_A)

    permit_types = [p.type for p in result.required_permits]
    assert "BASIX" in permit_types, "BASIX should be required for residential"
    assert "CC" in permit_types, "CC should always be required"
    assert "OC" in permit_types, "OC should always be required"

    # Should be CDC eligible (R2, no heritage, height < 8.5m)
    assert result.cdc_eligibility.eligible is True
    assert result.recommended_pathway == "CDC"
    assert "DA" not in permit_types, "DA should not be required when CDC is eligible"

    # No heritage/bushfire/flood flags
    assert len(result.risk_flags) == 0

    # Timeline should have steps
    assert len(result.timeline) > 0

    # Parramatta CDC median = 10 days
    assert result.estimated_days == 10


@pytest.mark.asyncio
async def test_scenario_b_mixed_use_surry_hills(classifier):
    """Scenario B: Heritage 6-storey in Surry Hills — DA required, many flags."""
    result = await classifier.classify_project(SCENARIO_B)

    permit_types = [p.type for p in result.required_permits]

    # Heritage = no CDC
    assert result.cdc_eligibility.eligible is False
    assert result.recommended_pathway == "DA"
    assert "DA" in permit_types

    # Heritage conservation area → Heritage IS required
    assert "Heritage_IS" in permit_types

    # Residential flat 6 storeys → SEPP65
    assert "SEPP65" in permit_types

    # 150 veh/day → Traffic IA
    assert "Traffic_IA" in permit_types

    # Near noise source → Acoustic
    assert "Acoustic" in permit_types

    # Previous commercial use → Contamination
    assert "Contamination" in permit_types

    # Risk flags should include heritage
    risk_categories = [r.category for r in result.risk_flags]
    assert "Heritage" in risk_categories


@pytest.mark.asyncio
async def test_scenario_c_commercial_fitout(classifier):
    """Scenario C: Commercial change-of-use — DA pathway, acoustic required."""
    result = await classifier.classify_project(SCENARIO_C)

    permit_types = [p.type for p in result.required_permits]

    # B4 zoning, not residential height issue — check CDC eligibility
    assert "CC" in permit_types
    assert "OC" in permit_types

    # Near noise source
    assert "Acoustic" in permit_types

    # Previous commercial → contamination
    assert "Contamination" in permit_types

    # Not residential, so no BASIX
    # (BASIX only for residential)
    # Commercial project_type doesn't contain "residential"
    assert "BASIX" not in permit_types


@pytest.mark.asyncio
async def test_scenario_d_granny_flat_bushfire(classifier):
    """Scenario D: Granny flat on bushfire land — CDC possible with conditions."""
    result = await classifier.classify_project(SCENARIO_D)

    permit_types = [p.type for p in result.required_permits]

    # Residential → BASIX
    assert "BASIX" in permit_types

    # Bushfire → BAL assessment
    assert "BAL" in permit_types

    # Bushfire CDC is possible with conditions
    assert result.cdc_eligibility.eligible is True
    assert "bush fire" in result.cdc_eligibility.reason.lower()

    # Risk flags should include bushfire
    risk_categories = [r.category for r in result.risk_flags]
    assert "Bushfire" in risk_categories


@pytest.mark.asyncio
async def test_cdc_eligibility_heritage_exclusion(classifier):
    """Heritage areas should always exclude CDC."""
    project = ProjectInput(
        council="Mosman",
        zoning="R2",
        project_type="dual_occupancy",
        is_heritage=True,
    )
    result = await classifier.check_cdc_eligibility(project)
    assert result.eligible is False
    assert "heritage" in result.reason.lower()


@pytest.mark.asyncio
async def test_cdc_eligibility_excluded_zones(classifier):
    """Environmental zones should exclude CDC."""
    for zone in ["E1", "E2", "E3", "W1", "W2"]:
        project = ProjectInput(
            council="Northern Beaches",
            zoning=zone,
            project_type="residential",
        )
        result = await classifier.check_cdc_eligibility(project)
        assert result.eligible is False, f"{zone} should exclude CDC"


@pytest.mark.asyncio
async def test_cdc_eligibility_height_limit(classifier):
    """Residential over 8.5m should not be CDC eligible."""
    project = ProjectInput(
        council="City of Parramatta",
        zoning="R3",
        project_type="residential",
        height_m=10,
    )
    result = await classifier.check_cdc_eligibility(project)
    assert result.eligible is False
    assert "height" in result.reason.lower()


@pytest.mark.asyncio
async def test_timeline_has_correct_steps(classifier):
    """DA timeline should have pre-DA, lodgement, assessment, determination steps."""
    result = await classifier.classify_project(SCENARIO_B)

    step_descriptions = [s.description.lower() for s in result.timeline]
    assert any("pre-da" in s for s in step_descriptions)
    assert any("lodge" in s for s in step_descriptions)
    assert any("assessment" in s for s in step_descriptions)
    assert any("determination" in s for s in step_descriptions)

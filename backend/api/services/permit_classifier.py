"""NSW Permit Classifier — determines required permits for a development project."""

from typing import Optional
from pydantic import BaseModel, Field
from .onyx_client import OnyxClient

# NSW Council processing time data (days, median)
COUNCIL_PROCESSING_TIMES = {
    "City of Sydney": {"DA_median": 82, "DA_p80": 140, "CDC_median": 12},
    "City of Parramatta": {"DA_median": 68, "DA_p80": 110, "CDC_median": 10},
    "Inner West": {"DA_median": 95, "DA_p80": 160, "CDC_median": 12},
    "Northern Beaches": {"DA_median": 75, "DA_p80": 130, "CDC_median": 11},
    "Cumberland": {"DA_median": 60, "DA_p80": 95, "CDC_median": 10},
    "Blacktown": {"DA_median": 55, "DA_p80": 90, "CDC_median": 9},
    "Waverley": {"DA_median": 88, "DA_p80": 145, "CDC_median": 13},
    "Mosman": {"DA_median": 91, "DA_p80": 155, "CDC_median": 14},
    "default": {"DA_median": 75, "DA_p80": 125, "CDC_median": 11},
}

# NSW Permit rules
PERMIT_RULES = {
    "DA": {
        "description": "Development Application",
        "authority": "Local Council",
        "legislation": "EP&A Act 1979 s4.2",
        "portal": "https://www.planningportal.nsw.gov.au",
    },
    "CDC": {
        "description": "Complying Development Certificate",
        "authority": "Council or Accredited Certifier",
        "legislation": "EP&A Act 1979 s4.26-4.34",
        "portal": "https://www.planningportal.nsw.gov.au",
    },
    "CC": {
        "description": "Construction Certificate",
        "authority": "Council or Accredited Certifier",
        "legislation": "EP&A Act 1979 s6.2",
    },
    "OC": {
        "description": "Occupation Certificate",
        "authority": "Principal Certifier",
        "legislation": "EP&A Act 1979 s6.9",
    },
    "BASIX": {
        "description": "BASIX Certificate",
        "authority": "NSW Department of Planning (online tool)",
        "legislation": "SEPP (BASIX) 2004",
        "portal": "https://www.basix.nsw.gov.au",
    },
    "Heritage_IS": {
        "description": "Heritage Impact Statement",
        "authority": "NSW Heritage Council / Local Council",
        "legislation": "EP&A Act s5.10 / Heritage Act 1977",
    },
    "BAL": {
        "description": "Bushfire Attack Level Assessment",
        "authority": "Accredited bush fire consultant",
        "legislation": "Planning for Bush Fire Protection 2019",
    },
    "Flood_IA": {
        "description": "Flood Impact Assessment",
        "authority": "Council",
    },
    "BCA_Report": {
        "description": "Biodiversity Development Assessment Report",
        "authority": "Accredited assessor",
        "legislation": "Biodiversity Conservation Act 2016",
    },
    "SEPP65": {
        "description": "SEPP 65 Design Review Panel",
        "authority": "Design Review Panel",
        "legislation": "SEPP (Housing) 2021 Division 1.6",
    },
    "Traffic_IA": {
        "description": "Traffic Impact Assessment",
        "authority": "Traffic engineer",
    },
    "Acoustic": {
        "description": "Acoustic Impact Assessment",
        "authority": "Acoustic engineer",
    },
    "Contamination": {
        "description": "Preliminary Contamination Report",
        "authority": "Environmental consultant",
    },
    "Integrated": {
        "description": "Integrated Development approval",
        "authority": "NSW Government agency",
        "legislation": "EP&A Act s4.46",
    },
}


# ── Pydantic Models ──────────────────────────────────────────────────────────

class ProjectInput(BaseModel):
    council: str
    zoning: str
    project_type: str
    development_type: str = "new_build"
    gfa_m2: Optional[float] = None
    height_m: Optional[float] = None
    storeys: Optional[int] = None
    site_area_m2: Optional[float] = None
    is_heritage: bool = False
    is_bushfire: bool = False
    is_flood: bool = False
    is_coastal: bool = False
    prev_land_use: Optional[str] = None
    veh_movements_per_day: int = 0
    near_noise_source: bool = False
    address: Optional[str] = None
    lot_dp: Optional[str] = None


class PermitRequirement(BaseModel):
    type: str
    description: str
    authority: str
    legislation: Optional[str] = None
    portal: Optional[str] = None


class ConditionalPermit(BaseModel):
    type: str
    note: str
    reason: Optional[str] = None


class CDCEligibility(BaseModel):
    eligible: bool
    reason: str


class RiskFlag(BaseModel):
    category: str
    description: str
    severity: str = "medium"


class TimelineStep(BaseModel):
    step: str
    description: str
    estimated_weeks: str
    notes: Optional[str] = None


class PermitAssessment(BaseModel):
    required_permits: list[PermitRequirement]
    conditional_permits: list[ConditionalPermit]
    recommended_pathway: str
    estimated_days: int
    council_processing_p80: Optional[int] = None
    risk_flags: list[RiskFlag] = Field(default_factory=list)
    timeline: list[TimelineStep] = Field(default_factory=list)
    cdc_eligibility: CDCEligibility
    disclaimer: str = (
        "This assessment is AI-generated guidance based on publicly available "
        "NSW planning legislation and Council policies. It is not legal or planning advice. "
        "Always verify requirements with your Council and engage a registered town planner "
        "or solicitor before lodging a development application."
    )


# ── Classifier ────────────────────────────────────────────────────────────────

class PermitClassifier:
    """Classifies required permits for NSW development projects."""

    def __init__(self, onyx_client: Optional[OnyxClient] = None):
        self.onyx = onyx_client or OnyxClient()

    async def classify_project(self, project: ProjectInput) -> PermitAssessment:
        """Run full permit classification for a project."""
        required: list[str] = []
        conditional: list[ConditionalPermit] = []
        risk_flags: list[RiskFlag] = []

        # Always required for residential
        if "residential" in project.project_type or project.project_type in [
            "dual_occupancy", "secondary_dwelling", "granny_flat",
        ]:
            required.append("BASIX")

        # DA vs CDC assessment
        cdc = await self.check_cdc_eligibility(project)
        if cdc.eligible:
            required.append("CDC")
            conditional.append(ConditionalPermit(
                type="DA", note="DA not needed — CDC pathway available", reason=cdc.reason
            ))
        else:
            required.append("DA")
            conditional.append(ConditionalPermit(
                type="CDC", note="CDC not available", reason=cdc.reason
            ))

        required.append("CC")
        required.append("OC")

        # Conditional permits
        if project.is_heritage:
            required.append("Heritage_IS")
            risk_flags.append(RiskFlag(
                category="Heritage",
                description="Site is in a heritage conservation area — Heritage Impact Statement required",
                severity="high",
            ))

        if project.is_bushfire:
            required.append("BAL")
            risk_flags.append(RiskFlag(
                category="Bushfire",
                description="Site is on bush fire prone land — BAL Assessment required",
                severity="high",
            ))

        if project.is_flood:
            required.append("Flood_IA")
            risk_flags.append(RiskFlag(
                category="Flooding",
                description="Site is in a flood planning area — Flood Impact Assessment required",
                severity="high",
            ))

        if (project.gfa_m2 or 0) > 5000 or (project.height_m or 0) > 25:
            conditional.append(ConditionalPermit(
                type="BCA_Report",
                note="Likely triggered — confirm with ecologist",
            ))

        if project.project_type == "residential_flat" and (project.storeys or 0) >= 3:
            required.append("SEPP65")

        if project.veh_movements_per_day >= 100:
            required.append("Traffic_IA")

        if project.near_noise_source:
            required.append("Acoustic")

        if project.prev_land_use in ["industrial", "commercial", "agricultural"]:
            required.append("Contamination")
            risk_flags.append(RiskFlag(
                category="Contamination",
                description=f"Previous land use was {project.prev_land_use} — contamination report likely required",
                severity="medium",
            ))

        council = project.council
        times = COUNCIL_PROCESSING_TIMES.get(council, COUNCIL_PROCESSING_TIMES["default"])
        pathway = "CDC" if cdc.eligible else "DA"
        est_days = times["CDC_median"] if cdc.eligible else times["DA_median"]

        timeline = self.estimate_timeline(project, pathway, council)

        permit_reqs = []
        for p in required:
            if p in PERMIT_RULES:
                rule = PERMIT_RULES[p]
                permit_reqs.append(PermitRequirement(
                    type=p,
                    description=rule["description"],
                    authority=rule["authority"],
                    legislation=rule.get("legislation"),
                    portal=rule.get("portal"),
                ))

        return PermitAssessment(
            required_permits=permit_reqs,
            conditional_permits=conditional,
            recommended_pathway=pathway,
            estimated_days=est_days,
            council_processing_p80=times.get("DA_p80") if pathway == "DA" else None,
            risk_flags=risk_flags,
            timeline=timeline,
            cdc_eligibility=cdc,
        )

    async def check_cdc_eligibility(self, project: ProjectInput) -> CDCEligibility:
        """Check if project qualifies for Complying Development Certificate."""
        if project.is_heritage:
            return CDCEligibility(
                eligible=False,
                reason="Heritage conservation area — DA required (EP&A Act s4.27)",
            )

        excluded_zones = ["E1", "E2", "E3", "W1", "W2", "MU1"]
        if project.zoning.upper() in excluded_zones:
            return CDCEligibility(
                eligible=False,
                reason=f"{project.zoning} zone excludes complying development",
            )

        if (project.height_m or 0) > 8.5 and "residential" in project.project_type:
            return CDCEligibility(
                eligible=False,
                reason="Height exceeds CDC code limit of 8.5m for residential",
            )

        if project.is_bushfire:
            return CDCEligibility(
                eligible=True,
                reason="CDC possible but must meet SEPP Housing bush fire provisions",
            )

        return CDCEligibility(
            eligible=True,
            reason="Project appears to meet Exempt & Complying Development Codes 2008",
        )

    def estimate_timeline(
        self, project: ProjectInput, pathway: str, council: str
    ) -> list[TimelineStep]:
        """Estimate a timeline for the permit process."""
        times = COUNCIL_PROCESSING_TIMES.get(council, COUNCIL_PROCESSING_TIMES["default"])

        if pathway == "CDC":
            return [
                TimelineStep(step="1", description="Engage accredited certifier", estimated_weeks="1"),
                TimelineStep(step="2", description="Prepare CDC application package", estimated_weeks="2-3"),
                TimelineStep(step="3", description="Lodge CDC application", estimated_weeks="1"),
                TimelineStep(
                    step="4",
                    description=f"CDC assessment ({council})",
                    estimated_weeks=f"{times['CDC_median'] // 7}",
                    notes=f"Median {times['CDC_median']} days for {council}",
                ),
                TimelineStep(step="5", description="Obtain Construction Certificate", estimated_weeks="1-2"),
                TimelineStep(step="6", description="Construction + inspections", estimated_weeks="Variable"),
                TimelineStep(step="7", description="Obtain Occupation Certificate", estimated_weeks="1-2"),
            ]

        return [
            TimelineStep(
                step="1",
                description=f"Pre-DA meeting with {council}",
                estimated_weeks="1-2",
                notes="Recommended but not mandatory",
            ),
            TimelineStep(step="2", description="Prepare DA package (plans, SEE, reports)", estimated_weeks="3-6"),
            TimelineStep(step="3", description="Lodge DA on NSW Planning Portal", estimated_weeks="1"),
            TimelineStep(
                step="4",
                description="Neighbour notification period",
                estimated_weeks="2",
                notes="14-day statutory minimum",
            ),
            TimelineStep(
                step="5",
                description=f"Council assessment ({council})",
                estimated_weeks=f"{times['DA_median'] // 7}-{times['DA_p80'] // 7}",
                notes=f"Median {times['DA_median']} days, 80th percentile {times['DA_p80']} days",
            ),
            TimelineStep(
                step="6",
                description="Additional information period (if requested)",
                estimated_weeks="2-4",
                notes="Stop-the-clock — does not count towards assessment time",
            ),
            TimelineStep(step="7", description="Determination", estimated_weeks="1"),
            TimelineStep(step="8", description="Obtain Construction Certificate", estimated_weeks="1-2"),
            TimelineStep(step="9", description="Construction + inspections", estimated_weeks="Variable"),
            TimelineStep(step="10", description="Obtain Occupation Certificate", estimated_weeks="1-2"),
        ]

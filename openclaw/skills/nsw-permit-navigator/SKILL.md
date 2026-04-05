# NSW Permit Navigator — OpenClaw Skill

## What This Skill Does

Gives your OpenClaw agent the ability to act as a full NSW development permit consultant.
Send a message from your phone describing your project, and the agent will:

- Identify every permit and approval required under NSW law
- Recommend DA vs CDC pathway with rationale
- Provide a step-by-step timeline with Council-specific durations
- Flag high-risk overlays (heritage, bushfire, flood, biodiversity)
- Query the Onyx knowledge base for the latest Council DCP requirements
- Draft a permit checklist you can act on immediately

## Installation

```bash
# From your OpenClaw directory
openclaw skills install nsw-permit-navigator

# Configure environment variables
export ONYX_API_URL="http://your-onyx-instance:3000"
export ONYX_API_KEY="your-onyx-api-key"
export ANTHROPIC_API_KEY="your-anthropic-key"
export FIRECRAWL_API_KEY="your-firecrawl-key"
```

## Trigger Phrases

Your agent will activate this skill when messages contain:

- "what permits do I need for..."
- "NSW planning / council approval / DA / development application"
- "complying development / CDC"
- "can I build..."
- "zoning / LEP / DCP"
- "is my project compliant"
- "permit checklist for..."

## Commands

### `permit check`
Runs a full permit assessment for a described project.

**Example prompts:**
```
"What permits do I need to build a 3-storey townhouse in Parramatta?"
"Can I do complying development for a secondary dwelling in Castle Hill?"
"I want to convert a commercial building to residential in Surry Hills — what approvals do I need?"
```

**Output format:**
```
📋 PERMIT ASSESSMENT — [Project Name]
📍 Location: [Address/Council/Zoning]

✅ REQUIRED PERMITS (in order):
1. [Permit Type] — [Authority] — Est. [X] weeks — [Fee estimate]
2. ...

⚡ RECOMMENDED PATHWAY: DA / CDC
   Reason: [...]

⚠️  RISK FLAGS:
   - Heritage Conservation Area → Heritage Impact Statement required
   - Bushfire Prone Land → BAL Assessment required

📅 INDICATIVE TIMELINE:
   Week 1-2: Pre-DA meeting with Council
   Week 3-6: Prepare DA package
   Week 7: Lodge on NSW Planning Portal
   Week 8-28: Council assessment (avg [X] days for [Council])
   ...

📎 NEXT STEPS:
   1. Book pre-DA meeting with [Council] Planning: [URL]
   2. Engage a registered surveyor for survey plan
   3. Type "generate DA checklist" to get your full document list
```

### `permit timeline [council]`
Shows average DA processing times for a specific Council.

**Example:**
```
"permit timeline Parramatta"
"How long does a DA take in Inner West?"
```

### `permit checklist`
Generates a full document checklist for lodgement.

**Example:**
```
"permit checklist for my Parramatta townhouse project"
```

### `permit status [reference]`
Checks current status of a lodged application.

**Example:**
```
"permit status DA/2025/001234"
"what's the status of my Parramatta DA?"
```

### `permit law [topic]`
Queries the Onyx knowledge base for specific NSW planning law.

**Example:**
```
"permit law heritage conservation Mosman"
"what does the Inner West DCP say about setbacks for dual occupancy?"
"SEPP Housing 2021 secondary dwelling requirements"
```

## Implementation

```python
# skill/nsw_permit_navigator.py

import os
import httpx
import asyncio
from typing import Optional

ONYX_API_URL = os.environ["ONYX_API_URL"]
ONYX_API_KEY = os.environ["ONYX_API_KEY"]
FIRECRAWL_API_KEY = os.environ["FIRECRAWL_API_KEY"]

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

# NSW Permit classification rules
PERMIT_RULES = {
    "DA": {
        "description": "Development Application",
        "authority": "Local Council",
        "always_required_if": "project does not meet CDC codes",
        "legislation": "EP&A Act 1979 s4.2",
        "portal": "https://www.planningportal.nsw.gov.au",
    },
    "CDC": {
        "description": "Complying Development Certificate",
        "authority": "Council or Accredited Certifier",
        "always_required_if": "project meets SEPP Exempt & Complying Development Codes 2008",
        "legislation": "EP&A Act 1979 s4.26-4.34",
        "portal": "https://www.planningportal.nsw.gov.au",
    },
    "CC": {
        "description": "Construction Certificate",
        "authority": "Council or Accredited Certifier",
        "always_required_if": "building work is involved",
        "legislation": "EP&A Act 1979 s6.2",
        "note": "Can be lodged simultaneously with DA or after DA approval",
    },
    "OC": {
        "description": "Occupation Certificate",
        "authority": "Principal Certifier",
        "always_required_if": "new or substantially altered building being occupied",
        "legislation": "EP&A Act 1979 s6.9",
    },
    "BASIX": {
        "description": "BASIX Certificate",
        "authority": "NSW Department of Planning (online tool)",
        "always_required_if": "residential development in NSW",
        "legislation": "SEPP (BASIX) 2004",
        "portal": "https://www.basix.nsw.gov.au",
    },
    "Heritage_IS": {
        "description": "Heritage Impact Statement",
        "authority": "NSW Heritage Council / Local Council",
        "trigger": "site is heritage item or in heritage conservation area under LEP",
        "legislation": "EP&A Act s5.10 / Heritage Act 1977",
    },
    "BAL": {
        "description": "Bushfire Attack Level Assessment",
        "authority": "Accredited bush fire consultant",
        "trigger": "site is bush fire prone land (check Council map)",
        "legislation": "Planning for Bush Fire Protection 2019 / SEPP Housing s4.12",
    },
    "Flood_IA": {
        "description": "Flood Impact Assessment",
        "authority": "Council",
        "trigger": "site is in flood planning area under LEP",
    },
    "BCA_Report": {
        "description": "Biodiversity Development Assessment Report",
        "authority": "Accredited assessor",
        "trigger": "site >0.5ha, near sensitive land, or triggers biodiversity offset scheme",
        "legislation": "Biodiversity Conservation Act 2016",
    },
    "SEPP65": {
        "description": "SEPP 65 Design Review Panel",
        "authority": "Design Review Panel",
        "trigger": "residential flat building: 3+ storeys and 4+ dwellings",
        "legislation": "SEPP (Housing) 2021 Division 1.6",
    },
    "Traffic_IA": {
        "description": "Traffic Impact Assessment",
        "authority": "Traffic engineer (TfNSW review if >200 veh/day)",
        "trigger": "development generating 100+ vehicle movements per day",
    },
    "Acoustic": {
        "description": "Acoustic Impact Assessment",
        "authority": "Acoustic engineer",
        "trigger": "near arterial road, railway, entertainment venue, or industrial uses",
    },
    "Contamination": {
        "description": "Preliminary Contamination Report",
        "authority": "Environmental consultant",
        "trigger": "site previously used for industrial, commercial, agricultural purposes",
    },
    "Integrated": {
        "description": "Integrated Development approval",
        "authority": "NSW Government agency (e.g. DPI Water, RMS)",
        "trigger": "works involving Crown roads, water access licences, dams",
        "legislation": "EP&A Act s4.46",
    },
}

async def query_onyx(question: str, document_sets: list = None) -> str:
    """Query Onyx RAG for NSW planning law answers."""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{ONYX_API_URL}/api/chat/send-message",
            headers={"Authorization": f"Bearer {ONYX_API_KEY}"},
            json={
                "query": question,
                "document_sets": document_sets or ["nsw_planning_law", "council_dcps"],
                "search_type": "semantic",
            },
            timeout=30,
        )
        return response.json().get("answer", "")

async def classify_permits(project: dict) -> dict:
    """
    Classify required permits for a given project.
    
    project = {
        "council": "City of Parramatta",
        "zoning": "R2",
        "project_type": "dual_occupancy",
        "gfa_m2": 350,
        "height_m": 7.5,
        "is_heritage": False,
        "is_bushfire": False,
        "is_flood": False,
        "is_coastal": False,
        "prev_land_use": "residential",
        "veh_movements_per_day": 20,
        "near_noise_source": False,
    }
    """
    required = []
    conditional = []
    
    # Always required
    required.append("BASIX")  # All residential in NSW
    
    # DA vs CDC assessment
    cdc_eligible = await _check_cdc_eligibility(project)
    if cdc_eligible["eligible"]:
        required.append("CDC")
        conditional.append({
            "type": "DA",
            "note": "DA not needed — CDC pathway available",
            "reason": cdc_eligible["reason"]
        })
    else:
        required.append("DA")
        conditional.append({
            "type": "CDC",
            "note": "CDC not available",
            "reason": cdc_eligible["reason"]
        })
    
    required.append("CC")   # Always needed for building work
    required.append("OC")   # Always needed for occupation
    
    # Conditional permits
    if project.get("is_heritage"):
        required.append("Heritage_IS")
    
    if project.get("is_bushfire"):
        required.append("BAL")
    
    if project.get("is_flood"):
        required.append("Flood_IA")
    
    if project.get("gfa_m2", 0) > 5000 or project.get("height_m", 0) > 25:
        conditional.append({"type": "BCA_Report", "note": "Likely triggered — confirm with ecologist"})
    
    if (project.get("project_type") == "residential_flat" and 
        project.get("height_m", 0) >= 9):
        required.append("SEPP65")
    
    if project.get("veh_movements_per_day", 0) >= 100:
        required.append("Traffic_IA")
    
    if project.get("near_noise_source"):
        required.append("Acoustic")
    
    if project.get("prev_land_use") in ["industrial", "commercial", "agricultural"]:
        required.append("Contamination")
    
    council = project.get("council", "default")
    times = COUNCIL_PROCESSING_TIMES.get(council, COUNCIL_PROCESSING_TIMES["default"])
    
    return {
        "required_permits": [PERMIT_RULES[p] | {"type": p} for p in required if p in PERMIT_RULES],
        "conditional_permits": conditional,
        "recommended_pathway": "CDC" if cdc_eligible["eligible"] else "DA",
        "estimated_days": times["CDC_median"] if cdc_eligible["eligible"] else times["DA_median"],
        "council_processing_p80": times.get("DA_p80") if not cdc_eligible["eligible"] else None,
    }

async def _check_cdc_eligibility(project: dict) -> dict:
    """Check if project qualifies for Complying Development Certificate."""
    # Heritage areas → CDC not available
    if project.get("is_heritage"):
        return {"eligible": False, "reason": "Heritage conservation area — DA required (EP&A Act s4.27)"}
    
    # Specific zonings that exclude CDC
    excluded_zones = ["E1", "E2", "E3", "W1", "W2", "MU1"]
    if project.get("zoning", "").upper() in excluded_zones:
        return {"eligible": False, "reason": f"{project['zoning']} zone excludes complying development"}
    
    # Height limits for CDC (generally ≤8.5m for residential)
    if project.get("height_m", 0) > 8.5 and "residential" in project.get("project_type", ""):
        return {"eligible": False, "reason": "Height exceeds CDC code limit of 8.5m for residential"}
    
    # Bushfire prone land has additional CDC requirements
    if project.get("is_bushfire"):
        return {"eligible": True, "reason": "CDC possible but must meet SEPP Housing bush fire provisions"}
    
    return {"eligible": True, "reason": "Project appears to meet Exempt & Complying Development Codes 2008"}

async def check_permit_status(reference_number: str, council: str = None) -> dict:
    """Scrape NSW Planning Portal or Council tracker for permit status."""
    from firecrawl import FirecrawlApp
    
    app = FirecrawlApp(api_key=FIRECRAWL_API_KEY)
    
    # Try NSW Planning Portal first
    portal_url = f"https://www.planningportal.nsw.gov.au/track-application/{reference_number}"
    
    result = app.scrape_url(
        portal_url,
        params={
            "formats": ["json"],
            "jsonOptions": {
                "schema": {
                    "reference": "string",
                    "status": "string",
                    "lodgement_date": "string",
                    "determination_date": "string",
                    "description": "string",
                    "outstanding_items": "array",
                }
            }
        }
    )
    
    return result.get("json", {})
```

## Onyx Query Templates

The skill uses these query templates to extract precise answers from Onyx:

```python
QUERY_TEMPLATES = {
    "setback_residential": "What are the setback requirements for {project_type} in {council} {zone} zone under the DCP?",
    "height_limit": "What is the maximum building height for {zone} zoning in {council} under the LEP?",
    "floor_space_ratio": "What is the maximum floor space ratio (FSR) for {zone} in {council}?",
    "heritage_requirements": "What are the DA requirements for development in a heritage conservation area in {council}?",
    "secondary_dwelling": "What are the requirements for a secondary dwelling (granny flat) in {council} {zone} zone?",
    "cdc_codes": "What are the complying development code requirements for {project_type} under the Housing SEPP?",
    "car_parking": "What are the car parking requirements for {project_type} in {zone} zone under the {council} DCP?",
}
```

## Error Handling

```
If Onyx is unavailable:
  → Fall back to cached regulatory summary
  → Notify user: "Live knowledge base unavailable — using cached data from [date]. Verify with Council."

If Firecrawl fails to scrape Council site:
  → Return cached status if available
  → Suggest user check Council website directly: [URL]

If project details are insufficient:
  → Ask clarifying questions before running assessment
  → Minimum required: address/suburb, project type, approximate size
```

## Disclaimer (always append to outputs)

```
⚠️ DISCLAIMER: This assessment is AI-generated guidance based on publicly available 
NSW planning legislation and Council policies. It is not legal or planning advice. 
Always verify requirements with your Council and engage a registered town planner 
or solicitor before lodging a development application.
```

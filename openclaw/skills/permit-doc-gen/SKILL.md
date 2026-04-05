# Permit Doc Generator — OpenClaw Skill

## What This Skill Does

Generates professional first-draft NSW permit application documents from your phone.
Describe your project via Telegram, and the agent generates:

- **Statement of Environmental Effects (SEE)** — the core DA document
- **DA Cover Letter** — to the Council's Planning department  
- **BASIX Pre-Check Checklist** — sustainability requirements summary
- **Heritage Impact Statement** — if in a heritage area
- **Privacy & Acoustic Impact scope note** — identifying what specialist reports are needed
- **Permit Checklist PDF** — everything needed for lodgement

All documents are saved to your project folder and sent back as Telegram file attachments.

## Installation

```bash
openclaw skills install permit-doc-gen

export ONYX_API_URL="http://your-onyx-instance:3000"
export ONYX_API_KEY="your-key"
export ANTHROPIC_API_KEY="your-key"
export TELEGRAM_BOT_TOKEN="your-key"
export OUTPUT_DIR="/home/openclaw/permit_docs"
```

## Trigger Phrases

- "generate DA documents for..."
- "draft SEE for my project"
- "write a Statement of Environmental Effects"
- "create permit application package"
- "generate cover letter for Council"
- "make BASIX checklist"
- "what documents do I need for my DA?"

## Commands

### `docs generate [project_id]`
Generates the full document package for a project.

```
"generate all DA documents for my Parramatta project"

→ Generating 4 documents...
  ✅ Statement of Environmental Effects (Draft v1) — 12 pages
  ✅ DA Cover Letter — City of Parramatta Planning
  ✅ BASIX Pre-Check Checklist
  ✅ Permit Application Checklist
  📎 Files sent to Telegram
  ⚠️  Heritage Impact Statement: Not required (no heritage overlay)
  ⚠️  Acoustic Report: Required — engage acoustic engineer (near Westmead rail corridor)
```

### `docs see [project description]`
Generates just the Statement of Environmental Effects.

### `docs cover [council]`
Generates just the DA Cover Letter for a specific Council.

### `docs checklist`
Generates just the document checklist for lodgement.

### `docs update [doc_id] [instruction]`
Revises a previously generated document.

```
"update my SEE — add that we're providing 4 visitor parking spaces"
```

## SEE Document Structure

The generated Statement of Environmental Effects follows the standard NSW structure
required under the Environmental Planning and Assessment Regulation 2021 cl.2.3:

```
STATEMENT OF ENVIRONMENTAL EFFECTS

Project: [Name]
Address: [Full address with Lot/DP]
Applicant: [Name]
Prepared: [Date]

PART 1 — INTRODUCTION
  1.1 Background and Context
  1.2 The Site and Surrounds
  1.3 Proposed Development Description
  1.4 Statutory Framework

PART 2 — SITE ANALYSIS
  2.1 Site Description (area, frontage, slope, vegetation)
  2.2 Existing Improvements
  2.3 Surrounding Development and Character
  2.4 Services and Infrastructure
  2.5 Site Constraints (heritage, flooding, bushfire, contamination)

PART 3 — STATUTORY ASSESSMENT
  3.1 Environmental Planning Instruments
      3.1.1 State Environmental Planning Policies
           - SEPP (Housing) 2021
           - SEPP (Resilience and Hazards) 2021
           - SEPP (Biodiversity and Conservation) 2021
           - SEPP (Transport and Infrastructure) 2021
           [others as applicable]
      3.1.2 [Council Name] Local Environmental Plan [Year]
           - Permissibility
           - Zone objectives
           - Lot size
           - Height of buildings
           - Floor space ratio
           - [Other applicable clauses]
      3.1.3 [Council Name] Development Control Plan [Year]
           - Chapter X: [Relevant chapter]
           [Setbacks, parking, landscaping, privacy, solar access, etc.]
  3.2 Section 4.15 Matters for Consideration (EP&A Act)
      (a) Environmental planning instruments [covered above]
      (b) Draft instruments
      (c) Development control plans [covered above]
      (d)(i) Likely impacts on built environment
      (d)(ii) Likely impacts on natural environment
      (e) Suitability of the site for the development
      (f) Any submissions
      (g) Public interest

PART 4 — IMPACT ASSESSMENT
  4.1 Visual and Streetscape Impact
  4.2 Overshadowing (shadow diagrams reference)
  4.3 Privacy
  4.4 Traffic and Parking
  4.5 Noise and Vibration
  4.6 Waste Management
  4.7 Stormwater and Drainage
  4.8 Landscaping
  4.9 BASIX / Sustainability

PART 5 — CONCLUSION
  5.1 Planning Merit Summary
  5.2 Conditions of Consent Anticipated

APPENDICES
  A — Site Survey Plan
  B — Architectural Plans (list)
  C — BASIX Certificate
  D — [Other supporting documents]
```

## Implementation

```python
# skill/permit_doc_gen.py

import os
import asyncio
import anthropic
import httpx
from pathlib import Path
from datetime import date
from typing import Optional
import subprocess

ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]
ONYX_API_URL = os.environ["ONYX_API_URL"]
ONYX_API_KEY = os.environ["ONYX_API_KEY"]
OUTPUT_DIR = Path(os.environ.get("OUTPUT_DIR", "/tmp/permit_docs"))
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

async def query_onyx_for_project(project: dict) -> dict:
    """Fetch relevant DCP/LEP requirements from Onyx for the project."""
    council = project["council"]
    zone = project["zoning"]
    project_type = project["project_type"]
    
    queries = {
        "zone_objectives": f"What are the objectives of {zone} zone in {council} LEP?",
        "permissibility": f"Is {project_type} permissible in {zone} zone in {council}?",
        "height_limits": f"What is the maximum building height in {zone} zone {council} LEP?",
        "fsr": f"What is the maximum floor space ratio in {zone} zone {council} LEP?",
        "setbacks": f"What are the setback requirements for {project_type} in {zone} zone {council} DCP?",
        "parking": f"What are parking requirements for {project_type} in {council} DCP?",
        "landscaping": f"What are landscaping requirements in {council} DCP for residential development?",
    }
    
    results = {}
    async with httpx.AsyncClient() as http_client:
        for key, query in queries.items():
            response = await http_client.post(
                f"{ONYX_API_URL}/api/chat/send-message",
                headers={"Authorization": f"Bearer {ONYX_API_KEY}"},
                json={"query": query, "document_sets": ["council_dcps", "nsw_planning_law"]},
                timeout=30,
            )
            results[key] = response.json().get("answer", "Refer to Council DCP directly.")
    
    return results

async def generate_see(project: dict) -> str:
    """Generate Statement of Environmental Effects using Claude + Onyx context."""
    
    # First, get planning context from Onyx
    planning_context = await query_onyx_for_project(project)
    
    system_prompt = """You are an expert NSW town planner with 20 years of experience 
preparing development applications for Sydney metropolitan councils.

Your task is to write a professional, thorough Statement of Environmental Effects (SEE) 
that will satisfy Council planners and demonstrate planning merit.

Requirements:
- Use Australian English throughout
- Cite specific legislation correctly (e.g., "pursuant to clause 4.3 of the [Council] LEP")
- Address ALL matters under s4.15 of the EP&A Act 1979
- Be factual and professional — avoid marketing language
- Flag where specialist reports are needed (traffic, acoustic, heritage, etc.) with [SPECIALIST REPORT REQUIRED]
- Use exact DCP/LEP clause numbers where provided
- Structure exactly as specified in the SEE_STRUCTURE
- Write at approximately 2,500-4,000 words for a standard residential project"""

    user_prompt = f"""Generate a Statement of Environmental Effects for this project:

PROJECT DETAILS:
- Address: {project.get('address', '[ADDRESS]')}
- Lot/DP: {project.get('lot_dp', '[LOT/DP]')}
- Council: {project['council']}
- Zoning: {project['zoning']} under {project['council']} LEP
- Proposed Development: {project['project_type']}
- Gross Floor Area: {project.get('gfa_m2', '[TBC]')} m²
- Building Height: {project.get('height_m', '[TBC]')} m / {project.get('storeys', '[TBC]')} storeys
- Site Area: {project.get('site_area_m2', '[TBC]')} m²
- Heritage: {'Yes — Heritage Conservation Area' if project.get('is_heritage') else 'No'}
- Bushfire Prone: {'Yes' if project.get('is_bushfire') else 'No'}
- Flood Planning Area: {'Yes' if project.get('is_flood') else 'No'}
- Applicant: {project.get('applicant_name', '[APPLICANT NAME]')}
- Architect/Designer: {project.get('designer_name', '[ARCHITECT/DESIGNER]')}

PLANNING CONTEXT FROM COUNCIL DCP/LEP:
Zone Objectives: {planning_context.get('zone_objectives', 'Refer to LEP')}
Permissibility: {planning_context.get('permissibility', 'Refer to LEP')}
Height Limit: {planning_context.get('height_limits', 'Refer to LEP')}
FSR: {planning_context.get('fsr', 'Refer to LEP')}
Setbacks: {planning_context.get('setbacks', 'Refer to DCP')}
Parking: {planning_context.get('parking', 'Refer to DCP')}
Landscaping: {planning_context.get('landscaping', 'Refer to DCP')}

Additional project details: {project.get('description', '')}

Write the complete SEE following the standard NSW structure. Use [PLACEHOLDER] for 
site-specific data you don't have (measurements, exact plan details, etc.)."""

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=6000,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}]
    )
    
    return message.content[0].text

async def generate_cover_letter(project: dict) -> str:
    """Generate DA Cover Letter to Council."""
    today = date.today().strftime("%-d %B %Y")
    
    prompt = f"""Write a professional DA Cover Letter to {project['council']} Council 
for this development application:

Project: {project.get('description', project['project_type'])}
Address: {project.get('address', '[ADDRESS]')}
Applicant: {project.get('applicant_name', '[APPLICANT]')}
Date: {today}

The letter should:
- Be addressed to the Manager, Development Assessment
- Reference the NSW Planning Portal lodgement
- Summarise the proposal in 2-3 sentences  
- List all enclosed documents
- Note willingness to attend pre-DA meeting if required
- Request expedited assessment if applicable
- Be professional but not overly formal
- Include standard disclaimer about professional review

Use Australian English. 1 page maximum."""

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=800,
        messages=[{"role": "user", "content": prompt}]
    )
    
    return message.content[0].text

async def generate_basix_checklist(project: dict) -> str:
    """Generate BASIX pre-check checklist and notes."""
    prompt = f"""Create a BASIX pre-check checklist for this NSW residential project:

Project Type: {project['project_type']}
GFA: {project.get('gfa_m2', 'TBC')} m²
Location: {project.get('address', '[ADDRESS]')}, NSW
Climate Zone: {project.get('climate_zone', '4 (Sydney Metropolitan)')}

Generate:
1. Key BASIX commitments typically required for this project type in Sydney
2. Checklist of what the architect/energy assessor needs to prepare
3. Common BASIX issues that cause DA delays and how to avoid them
4. Link to BASIX tool: https://www.basix.nsw.gov.au

Format as a practical checklist the builder can use."""

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1000,
        messages=[{"role": "user", "content": prompt}]
    )
    
    return message.content[0].text

async def generate_lodgement_checklist(project: dict, required_permits: list) -> str:
    """Generate full DA lodgement document checklist."""
    prompt = f"""Generate a comprehensive DA lodgement document checklist for {project['council']} Council.

Project: {project['project_type']} at {project.get('address', '[ADDRESS]')}
Required permits: {', '.join(required_permits)}
Heritage area: {'Yes' if project.get('is_heritage') else 'No'}
Bushfire prone: {'Yes' if project.get('is_bushfire') else 'No'}
Flood zone: {'Yes' if project.get('is_flood') else 'No'}

List every document required for lodgement on the NSW Planning Portal, organised by:
1. Mandatory documents (always required)
2. Conditional documents (based on project specifics)  
3. Supporting specialist reports (if applicable)
4. Council-specific requirements for {project['council']}

For each document, note: who prepares it, typical cost range (AUD), and how long it takes.
Use Australian English. Format as a clear checklist."""

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1500,
        messages=[{"role": "user", "content": prompt}]
    )
    
    return message.content[0].text

async def save_as_docx(content: str, filename: str) -> Path:
    """Convert markdown content to DOCX using python-docx."""
    import markdown
    from docx import Document
    from docx.shared import Pt, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    
    doc = Document()
    
    # Set margins
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1.2)
        section.right_margin = Inches(1.2)
    
    # Parse markdown and add to doc
    lines = content.split('\n')
    for line in lines:
        if line.startswith('# '):
            p = doc.add_heading(line[2:], level=1)
        elif line.startswith('## '):
            p = doc.add_heading(line[3:], level=2)
        elif line.startswith('### '):
            p = doc.add_heading(line[4:], level=3)
        elif line.startswith('- ') or line.startswith('* '):
            doc.add_paragraph(line[2:], style='List Bullet')
        elif line.strip():
            doc.add_paragraph(line)
    
    # Add disclaimer footer
    footer_para = doc.add_paragraph()
    footer_run = footer_para.add_run(
        "\n⚠️ DISCLAIMER: This document was generated by AI assistance and is a first draft only. "
        "It must be reviewed and verified by a registered town planner before lodgement. "
        "Always verify requirements with your Council."
    )
    footer_run.font.size = Pt(8)
    footer_run.font.italic = True
    
    output_path = OUTPUT_DIR / filename
    doc.save(output_path)
    return output_path

async def generate_full_package(project: dict, required_permits: list) -> dict:
    """Generate all documents for a project and return file paths."""
    results = {}
    
    # Generate all documents concurrently
    see, cover, basix, checklist = await asyncio.gather(
        generate_see(project),
        generate_cover_letter(project),
        generate_basix_checklist(project),
        generate_lodgement_checklist(project, required_permits),
    )
    
    safe_name = project.get('address', 'project').replace(' ', '_').replace('/', '-')[:30]
    
    # Save as DOCX files
    results["see"] = await save_as_docx(see, f"{safe_name}_SEE_draft.docx")
    results["cover_letter"] = await save_as_docx(cover, f"{safe_name}_Cover_Letter.docx")
    results["basix_checklist"] = await save_as_docx(basix, f"{safe_name}_BASIX_Checklist.docx")
    results["lodgement_checklist"] = await save_as_docx(checklist, f"{safe_name}_Lodgement_Checklist.docx")
    
    return results

async def send_docs_telegram(file_paths: dict, telegram_chat_id: str):
    """Send generated documents to Telegram."""
    import telegram
    bot = telegram.Bot(token=os.environ["TELEGRAM_BOT_TOKEN"])
    
    await bot.send_message(
        chat_id=telegram_chat_id,
        text="📎 Your permit documents are ready! Sending now...\n\n"
             "⚠️ Reminder: These are AI-generated drafts. Have them reviewed by a "
             "registered town planner before lodging."
    )
    
    for doc_type, file_path in file_paths.items():
        with open(file_path, 'rb') as f:
            await bot.send_document(
                chat_id=telegram_chat_id,
                document=f,
                filename=file_path.name,
                caption=f"📄 {doc_type.replace('_', ' ').title()}"
            )
```

## Conversation Flow Example

```
User (Telegram): "Generate DA documents for my dual occupancy in Parramatta. 
The site is 650m2, R2 zone, 15 Acacia Street Parramatta. 
Not in heritage area. Two x 3-bedroom units, 2 storeys each."

Agent: "Got it! Generating your DA documents now...
  ✅ Querying Parramatta DCP for R2 zone requirements...
  ✅ Generating Statement of Environmental Effects...
  ✅ Generating DA Cover Letter...
  ✅ Generating BASIX Pre-Check...
  ✅ Generating Lodgement Checklist...
  
  Sending 4 documents now 📎"

[4 DOCX files sent]

Agent: "⚠️ Important notes for your project:
  1. Your site area (650m²) is above Parramatta's minimum 500m² for dual occupancy ✅
  2. BASIX certificate required before lodgement
  3. You'll need shadow diagrams (4 seasonal diagrams at 9am/12pm/3pm)
  4. Pre-DA meeting with Council recommended — book at: [URL]
  5. Estimated DA timeframe: 68 days (Parramatta median)
  
  Type 'permit status check' once lodged to start tracking."
```

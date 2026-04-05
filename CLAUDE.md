# NSW Permit AI — Project Definition for Claude Code

## Project Overview

Build a prototype AI-powered NSW building permit and development approval assistant
that integrates **Onyx** (knowledge RAG engine), **OpenClaw** (agentic execution layer),
and **Firecrawl** (web data extraction) to help developers, architects, and builders:

1. Identify all required permits and approvals for any NSW development project
2. Get step-by-step guidance through the approval process
3. Auto-generate permit application documents (DA, CDC, SEE, BASIX checklist, etc.)
4. Monitor NSW government websites for regulatory updates in real-time
5. Track permit application status 24/7 via Telegram/WhatsApp

---

## Technology Stack

| Layer | Tool | Role |
|---|---|---|
| Knowledge Engine | Onyx (self-hosted, Docker) | RAG over NSW planning law, Council DCPs/LEPs |
| Agent Framework | OpenClaw (self-hosted) | 24/7 execution, Telegram/WA interface, skill orchestration |
| Web Data | Firecrawl (API) | Scrape JS-heavy government portals, structured extraction |
| LLM | Claude claude-sonnet-4-20250514 via Anthropic API | Reasoning, document generation |
| Database | PostgreSQL | Project tracking, permit status, document history |
| Queue | Redis | Scheduled monitoring jobs |
| Notifications | Telegram Bot API | Push alerts to users |

---

## Repository Structure

```
nsw-permit-ai/
├── CLAUDE.md                    ← This file
├── docker-compose.yml           ← Onyx + supporting services
├── .env.example                 ← All required env vars
│
├── onyx/
│   ├── connectors/              ← Onyx connector configs (NSW gov websites)
│   │   ├── nsw_planning_portal.json
│   │   ├── nsw_legislation.json
│   │   └── councils/
│   │       ├── sydney_city.json
│   │       ├── parramatta.json
│   │       ├── inner_west.json
│   │       ├── northern_beaches.json
│   │       └── cumberland.json
│   └── agents/
│       ├── permit_navigator.json   ← Onyx agent config
│       └── doc_generator.json      ← Onyx agent config
│
├── openclaw/
│   └── skills/
│       ├── nsw-permit-navigator/
│       │   └── SKILL.md
│       ├── gov-site-monitor/
│       │   └── SKILL.md
│       └── permit-doc-gen/
│           └── SKILL.md
│
├── firecrawl/
│   ├── crawl_targets.json       ← List of NSW gov URLs to monitor
│   └── extraction_schemas/
│       ├── council_dcp.json     ← Schema for DCP pages
│       ├── planning_alert.json  ← Schema for planning notices
│       └── permit_status.json   ← Schema for portal status pages
│
├── backend/
│   ├── api/                     ← FastAPI backend
│   │   ├── main.py
│   │   ├── routes/
│   │   │   ├── projects.py      ← Project CRUD
│   │   │   ├── permits.py       ← Permit tracking
│   │   │   └── documents.py     ← Document generation
│   │   └── services/
│   │       ├── onyx_client.py   ← Onyx API wrapper
│   │       ├── firecrawl_client.py
│   │       ├── permit_classifier.py  ← Classify required permits
│   │       └── doc_generator.py      ← Generate application docs
│   ├── workers/
│   │   ├── monitor_worker.py    ← Redis queue consumer, runs monitoring jobs
│   │   └── scheduler.py        ← Celery/APScheduler for periodic crawls
│   └── db/
│       ├── models.py
│       └── migrations/
│
├── frontend/
│   └── (optional simple React dashboard for permit tracking)
│
└── tests/
    ├── test_permit_classifier.py
    ├── test_doc_generator.py
    └── test_firecrawl_integration.py
```

---

## Core Data Models

```python
# Project — a development project being managed
Project:
  id, name, address, council, zoning, lot_dp
  project_type: "residential" | "commercial" | "industrial" | "mixed"
  development_type: "new_build" | "renovation" | "change_of_use" | "subdivision"
  gross_floor_area_m2, height_m, storeys
  is_heritage_area, is_flood_zone, is_bushfire_zone, is_coastal
  created_at, updated_at

# PermitApplication — one permit within a project
PermitApplication:
  id, project_id
  permit_type: "DA" | "CDC" | "CC" | "OC" | "BASIX" | "Heritage" | "Bushfire_BAL"
  reference_number (from council/portal)
  status: "not_started" | "in_preparation" | "lodged" | "under_assessment"
           | "additional_info_required" | "approved" | "refused" | "appealed"
  lodgement_date, target_determination_date, actual_determination_date
  council_officer_name, council_officer_email
  conditions (JSON array of conditions attached to approval)
  documents (JSON array of uploaded documents)
  last_checked_at, status_history (JSON)

# Document — generated or uploaded document
Document:
  id, project_id, permit_id
  doc_type: "SEE" | "cover_letter" | "basix_checklist" | "heritage_impact"
             | "traffic_impact" | "acoustic_report_scope" | "privacy_impact"
  content_markdown, content_html, content_pdf_path
  version, generated_at, reviewed_at

# RegulatoryUpdate — detected change in government website
RegulatoryUpdate:
  id, source_url, council_name, change_type
  summary, raw_diff
  affected_permit_types (JSON array)
  detected_at, notified_at
  affected_projects (JSON array of project IDs)
```

---

## NSW Permit Classification Logic

When given a project, the system must determine required permits. Key rules:

### Tier 1 — Always check:
- **DA (Development Application)** — default path for most developments
- **CDC (Complying Development Certificate)** — faster path if project meets SEPP codes
- **Construction Certificate (CC)** — always required after DA/CDC before building
- **Occupation Certificate (OC)** — always required before occupying
- **BASIX Certificate** — required for all residential developments in NSW

### Tier 2 — Conditional:
- **Heritage Impact Statement** → if LEP flags heritage item or conservation area
- **Bushfire Attack Level (BAL) Assessment** → if in bush fire prone land
- **Flood Impact Assessment** → if in flood planning area (check Council flood map)
- **Biodiversity Assessment** → if site >0.5 ha or near sensitive area
- **Contaminated Land Report** → if zoning was previously industrial/commercial
- **Traffic Impact Assessment** → if generating >100 vehicle movements/day
- **Acoustic Report** → if near arterial road, railway, or entertainment venue
- **SEPP 65 Design Review** → if residential flat building (4+ storeys or 4+ units)
- **Integrated Development** → if involving Crown roads, water/sewerage works

### Key NSW Legislation to index in Onyx:
- Environmental Planning and Assessment Act 1979 (EP&A Act)
- Environmental Planning and Assessment Regulation 2021
- State Environmental Planning Policy (Exempt and Complying Development Codes) 2008
- State Environmental Planning Policy (Housing) 2021
- State Environmental Planning Policy (Transport and Infrastructure) 2021
- Building Code of Australia / National Construction Code (NCC 2022)
- Each Council's Local Environmental Plan (LEP)
- Each Council's Development Control Plan (DCP)

---

## Firecrawl Target URLs

### Priority Tier 1 (crawl daily):
```json
[
  "https://www.planningportal.nsw.gov.au",
  "https://www.legislation.nsw.gov.au/view/whole/html/inforce/current/act-1979-203",
  "https://www.dpie.nsw.gov.au/housing-and-property/sepp-housing-2021",
  "https://www.basix.nsw.gov.au",
  "https://www.planning.nsw.gov.au/policy-and-legislation/exempt-and-complying-development"
]
```

### Priority Tier 2 (crawl per Council, weekly):
```json
[
  "https://www.cityofsydney.nsw.gov.au/planning-development/development-applications",
  "https://www.cityofparramatta.nsw.gov.au/planning-development",
  "https://www.innerwest.nsw.gov.au/build/development-applications",
  "https://www.northernbeaches.nsw.gov.au/services/planning-and-building",
  "https://www.cumberland.nsw.gov.au/planning-development",
  "https://www.blacktown.nsw.gov.au/Planning-and-development",
  "https://www.waverley.nsw.gov.au/council/building_and_development",
  "https://www.mosman.nsw.gov.au/development"
]
```

### Permit Status URLs (crawl per project, daily):
```
https://www.planningportal.nsw.gov.au/track-application/{reference_number}
https://{council}.nsw.gov.au/DA-tracker/{reference_number}
```

---

## Onyx Agent Configurations

### Agent 1: NSW Permit Navigator
```json
{
  "name": "NSW Permit Navigator",
  "description": "Expert in NSW development approvals. Given a project description, identifies all required permits and approvals, explains the process step by step, and advises on the fastest compliant pathway.",
  "system_prompt": "You are an expert NSW planning consultant with deep knowledge of the EP&A Act 1979, all NSW SEPPs, and local Council LEPs and DCPs. When a user describes their project, you: 1) Ask clarifying questions about location, zoning, scale, and site constraints. 2) Identify every permit and approval required. 3) Recommend whether DA or CDC is faster for their project. 4) Provide a step-by-step timeline with realistic durations based on the relevant Council. 5) Flag any high-risk items (heritage, bushfire, flooding, contamination) early. Always cite the specific legislation or Council policy that applies. Never give legal advice — recommend engaging a planner or solicitor for complex cases.",
  "tools": ["web_search", "knowledge_search"],
  "knowledge_sources": ["nsw_planning_law", "council_dcps", "sepp_library"]
}
```

### Agent 2: Document Generator
```json
{
  "name": "NSW Permit Document Generator",
  "description": "Generates first-draft permit application documents for NSW developments.",
  "system_prompt": "You are an expert NSW planning consultant who drafts permit application documents. Generate professional, thorough documents that address all relevant matters under the EP&A Act and Council DCP. Always structure documents to directly address assessment criteria. Flag sections requiring specialist input (traffic, acoustic, heritage). Use Australian English throughout.",
  "tools": ["knowledge_search", "artifact_generation"],
  "knowledge_sources": ["nsw_planning_law", "council_dcps", "document_templates"]
}
```

---

## Environment Variables Required

```bash
# Anthropic
ANTHROPIC_API_KEY=

# Onyx
ONYX_API_URL=http://localhost:3000
ONYX_API_KEY=

# Firecrawl
FIRECRAWL_API_KEY=

# Telegram (for OpenClaw notifications)
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=

# Database
DATABASE_URL=postgresql://user:pass@localhost:5432/nsw_permit_ai
REDIS_URL=redis://localhost:6379

# NSW Planning Portal (if API access available)
NSW_PLANNING_PORTAL_API_KEY=
```

---

## Implementation Phases

### Phase 1 — MVP (Week 1-2): Core RAG + Permit Classifier
- [ ] Deploy Onyx via Docker Compose
- [ ] Configure Firecrawl connectors for top 5 NSW gov URLs
- [ ] Index: EP&A Act, Housing SEPP, 5 major Council DCPs
- [ ] Build permit classifier API endpoint
- [ ] Build basic Onyx agent for permit navigation queries
- [ ] Test with 3 real project scenarios

### Phase 2 — Document Generation (Week 3-4)
- [ ] SEE (Statement of Environmental Effects) generator
- [ ] DA Cover Letter generator
- [ ] BASIX pre-check checklist generator
- [ ] Heritage overlay check + boilerplate Heritage Impact Statement
- [ ] PDF output via python-docx / WeasyPrint

### Phase 3 — OpenClaw Integration (Week 5-6)
- [ ] Install and configure OpenClaw on local server
- [ ] Deploy nsw-permit-navigator SKILL
- [ ] Deploy gov-site-monitor SKILL
- [ ] Deploy permit-doc-gen SKILL
- [ ] Connect Telegram bot for mobile access
- [ ] Test end-to-end via Telegram: describe project → get permit list → generate SEE

### Phase 4 — Live Monitoring (Week 7-8)
- [ ] Implement Redis-backed scheduled monitoring jobs
- [ ] Daily crawl of priority government URLs
- [ ] Change detection + diff analysis
- [ ] Push notifications to affected project owners
- [ ] Onyx auto-reindex on detected changes

---

## Testing Scenarios

Use these real-world scenarios to validate the prototype:

**Scenario A:** Dual-occupancy in Parramatta, R2 zoning, 650m2 lot, no heritage/flood
**Scenario B:** 6-storey mixed-use in Surry Hills (City of Sydney), heritage conservation area, SEPP 65 applies
**Scenario C:** Commercial fitout change-of-use in Westmead, near arterial road, acoustic concern
**Scenario D:** Granny flat (secondary dwelling) in Northern Beaches, bushfire prone land

---

## Key Constraints

- All data must stay within Australian jurisdiction (self-hosted Onyx, no data sent to overseas LLM except via Anthropic API which is GDPR/privacy compliant)
- Firecrawl must respect robots.txt of all government sites
- System must clearly state: "This is AI-generated guidance. Always verify with your Council and engage a registered planner for DA lodgement."
- Documents generated are first drafts only — must be reviewed by a qualified professional before lodgement

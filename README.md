# NSW Permit AI

AI-powered NSW building permit and development approval assistant for developers, architects, and builders.

## What It Does

1. **Permit Identification** — Given a project description, identifies all required permits (DA, CDC, CC, OC, BASIX, heritage, bushfire, flood, etc.)
2. **Step-by-Step Guidance** — Recommends DA vs CDC pathway with Council-specific timelines
3. **Document Generation** — Drafts SEE, DA cover letters, BASIX checklists, lodgement checklists via local LLM (Gemma 4) or Claude API
4. **Regulatory Monitoring** — Crawls NSW government sites daily/weekly, detects changes, sends Telegram alerts
5. **Permit Status Tracking** — Scrapes NSW Planning Portal for live application status

## Architecture

```
 User (Telegram / API)
        │
        ▼
 ┌─────────────┐     ┌────────────┐     ┌──────────────┐
 │  FastAPI     │────▶│  Onyx RAG  │────▶│ NSW Planning │
 │  Backend     │     │  Engine    │     │ Law + DCPs   │
 │  :8000       │     │  :3000     │     └──────────────┘
 └──────┬───────┘     └────────────┘
        │
   ┌────┼──────────┐
   │    │          │
   ▼    ▼          ▼
┌─────┐ ┌───────┐ ┌───────────┐
│Redis│ │Postgre│ │ Firecrawl │
│:6379│ │SQL    │ │ API       │
│     │ │:5432  │ │           │
└─────┘ └───────┘ └───────────┘
```

## Tech Stack

| Layer | Tool |
|---|---|
| Knowledge/RAG | Onyx (self-hosted, Docker) |
| Agent Framework | OpenClaw (Telegram/WhatsApp) |
| Web Scraping | Firecrawl API |
| LLM | Gemma 4 via Ollama (local) or Claude Sonnet (cloud) |
| Backend | FastAPI (Python 3.11+, async) |
| Database | PostgreSQL 15 + Redis 7 |
| Notifications | Telegram Bot API |

## Quick Start

```bash
# 1. Clone and configure
git clone <repo-url>
cd nsw-permit-ai
cp .env.example .env
# Default uses Ollama (local) — no API keys needed for LLM!
# Optionally edit .env to add FIRECRAWL_API_KEY, TELEGRAM_BOT_TOKEN, etc.

# 2. Install Ollama + Gemma 4 (local LLM — no API key needed)
curl -fsSL https://ollama.com/install.sh | sh
ollama pull gemma4:e4b

# 3. Start everything
make setup

# 4. Verify Ollama is working
python scripts/test_ollama.py

# 5. Test
make test

# 6. API docs
open http://localhost:8000/docs
```

### LLM Configuration

By default the project uses **Ollama + Gemma 4 (e4b)** locally — no API keys required.

To switch to Claude (higher quality but requires API key):
```bash
# In .env:
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...
```

## API Usage

### Create a project
```bash
curl -X POST http://localhost:8000/api/projects \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Parramatta Dual Occupancy",
    "council": "City of Parramatta",
    "zoning": "R2",
    "project_type": "dual_occupancy",
    "development_type": "new_build",
    "gross_floor_area_m2": 350,
    "height_m": 7.5,
    "site_area_m2": 650,
    "address": "15 Acacia Street, Parramatta NSW 2150"
  }'
```

### Run permit assessment
```bash
curl -X POST http://localhost:8000/api/projects/1/assess
```

### Generate document package
```bash
curl -X POST http://localhost:8000/api/projects/1/documents/generate
```

### Check for regulatory changes
```bash
curl -X POST http://localhost:8000/api/monitoring/check-now
```

### List recent regulatory changes
```bash
curl http://localhost:8000/api/monitoring/changes
```

## OpenClaw Skills Installation

```bash
# On your OpenClaw server:
openclaw skills install nsw-permit-navigator
openclaw skills install gov-site-monitor
openclaw skills install permit-doc-gen
```

## Telegram Bot Setup

1. Create a bot via @BotFather on Telegram
2. Add `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` to `.env`
3. Message the bot: "What permits do I need for a dual occupancy in Parramatta?"

## Background Monitoring

```bash
# Start the monitoring scheduler
make monitor

# Schedule:
#   Daily 2AM AEST — NSW state legislation
#   Weekly Sunday 3AM AEST — Council DCP/LEP pages
#   Weekdays 9AM — Active permit status checks
```

## Testing

```bash
# Unit tests
make test

# Integration tests
make test-integration

# Lint check
make lint
```

## NSW Planning Resources

- [NSW Planning Portal](https://www.planningportal.nsw.gov.au)
- [EP&A Act 1979](https://www.legislation.nsw.gov.au/view/whole/html/inforce/current/act-1979-203)
- [SEPP Housing 2021](https://www.planning.nsw.gov.au/policy-and-legislation/housing-and-property/sepp-housing-2021)
- [BASIX](https://www.basix.nsw.gov.au)
- [Exempt & Complying Development Codes](https://www.planning.nsw.gov.au/policy-and-legislation/exempt-and-complying-development)

## Disclaimer

This is AI-generated guidance based on publicly available NSW planning legislation and Council policies. **It is not legal or planning advice.** Always verify requirements with your Council and engage a registered town planner or solicitor before lodging a development application. Documents generated are first drafts only and must be reviewed by a qualified professional before lodgement.

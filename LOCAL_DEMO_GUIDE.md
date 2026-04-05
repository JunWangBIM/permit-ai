# NSW Permit AI — Local Demo Guide

## Prerequisites

- Ollama installed at `/usr/local/bin/ollama`
- Gemma 4 model downloaded (`gemma4:e4b`)
- Python packages installed via `~/miniconda3/bin/pip`

## Start the Demo

### 1. Start Ollama (LLM server)

```bash
/usr/local/bin/ollama serve &
```

Wait a few seconds, then verify it's running:

```bash
/usr/local/bin/ollama list
```

You should see `gemma4:e4b` in the list.

### 2. Start the FastAPI server

```bash
cd /Users/junwang/Library/CloudStorage/OneDrive-WesternSydneyUniversity/JW_WSU/000Code/ComplianceAgent/nsw-permit-ai

DATABASE_URL="sqlite+aiosqlite:///nsw_permit_ai.db" \
LLM_PROVIDER=ollama \
OLLAMA_MODEL=gemma4:e4b \
~/miniconda3/bin/python -m uvicorn backend.api.main:app --host 0.0.0.0 --port 8000
```

### 3. Open in browser

Go to: **http://localhost:8000**

## Stop the Demo

### 1. Stop the FastAPI server

Press `Ctrl+C` in the terminal where it's running.

### 2. Stop Ollama

```bash
pkill ollama
```

## Quick Notes

- The SQLite database (`nsw_permit_ai.db`) persists between sessions — your projects and documents are saved.
- Document generation takes ~10 minutes on CPU (Gemma 4 is a large model). Assessment and all other features are instant.
- If port 8000 is already in use: `lsof -ti:8000 | xargs kill`
- The static demo (no server needed) is at: https://junwangbim.github.io/permit-ai/

"""NSW Permit AI — FastAPI Application."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .routes import projects, permits, documents, monitoring

app = FastAPI(
    title="NSW Permit AI",
    description="AI-powered NSW building permit and development approval assistant",
    version="0.1.0",
)

# CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routes
app.include_router(projects.router, prefix="/api", tags=["Projects"])
app.include_router(permits.router, prefix="/api", tags=["Permits"])
app.include_router(documents.router, prefix="/api", tags=["Documents"])
app.include_router(monitoring.router, prefix="/api", tags=["Monitoring"])

# Serve frontend
FRONTEND_DIR = Path(__file__).parent.parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.on_event("startup")
async def startup():
    """Create database tables on startup (for SQLite local dev)."""
    from ..db.database import init_db
    await init_db()


@app.get("/health")
async def health_check():
    from .services.llm_client import LLMClient
    llm = LLMClient()
    llm_status = await llm.health_check()
    return {"status": "healthy", "service": "nsw-permit-ai", "llm": llm_status}


@app.get("/")
async def serve_frontend():
    """Serve the main frontend page."""
    index = FRONTEND_DIR / "index.html"
    if index.exists():
        return FileResponse(str(index))
    return {"message": "NSW Permit AI API — visit /docs for API documentation"}

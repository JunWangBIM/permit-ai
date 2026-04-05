"""Async SQLAlchemy engine and session setup.

Uses SQLite for local development (no Docker needed) or PostgreSQL in production.
"""

import os
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

DATABASE_URL = os.environ.get("DATABASE_URL", "")

# Default to local SQLite if no PostgreSQL configured
if not DATABASE_URL or "postgresql" in DATABASE_URL:
    try:
        import asyncpg  # noqa: F401
        if DATABASE_URL:
            _url = DATABASE_URL
        else:
            _url = "sqlite+aiosqlite:///nsw_permit_ai.db"
    except ImportError:
        _url = "sqlite+aiosqlite:///nsw_permit_ai.db"
else:
    _url = DATABASE_URL

# SQLite fallback
if "sqlite" in _url:
    engine = create_async_engine(_url, echo=False)
else:
    engine = create_async_engine(_url, echo=False, pool_size=10, max_overflow=20)

async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def init_db():
    """Create all tables (for SQLite local development)."""
    async with engine.begin() as conn:
        from .models import Project, PermitApplication, Document, RegulatoryUpdate  # noqa: F401
        await conn.run_sync(Base.metadata.create_all)


async def get_db() -> AsyncSession:
    """FastAPI dependency that yields an async database session."""
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

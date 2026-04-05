"""SQLAlchemy models for NSW Permit AI."""

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text, Boolean, func
from sqlalchemy.dialects.postgresql import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    address: Mapped[Optional[str]] = mapped_column(String(500))
    council: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    zoning: Mapped[str] = mapped_column(String(50), nullable=False)
    lot_dp: Mapped[Optional[str]] = mapped_column(String(100))

    project_type: Mapped[str] = mapped_column(String(50), nullable=False)
    development_type: Mapped[str] = mapped_column(String(50), nullable=False)

    gross_floor_area_m2: Mapped[Optional[float]] = mapped_column(Float)
    height_m: Mapped[Optional[float]] = mapped_column(Float)
    storeys: Mapped[Optional[int]] = mapped_column(Integer)
    site_area_m2: Mapped[Optional[float]] = mapped_column(Float)

    is_heritage_area: Mapped[bool] = mapped_column(Boolean, default=False)
    is_flood_zone: Mapped[bool] = mapped_column(Boolean, default=False)
    is_bushfire_zone: Mapped[bool] = mapped_column(Boolean, default=False)
    is_coastal: Mapped[bool] = mapped_column(Boolean, default=False)

    prev_land_use: Mapped[Optional[str]] = mapped_column(String(100))
    veh_movements_per_day: Mapped[Optional[int]] = mapped_column(Integer)
    near_noise_source: Mapped[bool] = mapped_column(Boolean, default=False)

    owner_telegram_id: Mapped[Optional[str]] = mapped_column(String(100))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    permits: Mapped[list["PermitApplication"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    documents: Mapped[list["Document"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )


class PermitApplication(Base):
    __tablename__ = "permit_applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id"), nullable=False, index=True
    )
    permit_type: Mapped[str] = mapped_column(String(50), nullable=False)
    reference_number: Mapped[Optional[str]] = mapped_column(String(100))

    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="not_started", index=True
    )

    lodgement_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    target_determination_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True)
    )
    actual_determination_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True)
    )

    council_officer_name: Mapped[Optional[str]] = mapped_column(String(255))
    council_officer_email: Mapped[Optional[str]] = mapped_column(String(255))

    conditions: Mapped[Optional[dict]] = mapped_column(JSON, default=list)
    documents_list: Mapped[Optional[dict]] = mapped_column(JSON, default=list)
    status_history: Mapped[Optional[dict]] = mapped_column(JSON, default=list)

    last_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    project: Mapped["Project"] = relationship(back_populates="permits")

    __table_args__ = (
        Index("ix_permit_project_status", "project_id", "status"),
    )


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    permit_id: Mapped[Optional[int]] = mapped_column(Integer)

    doc_type: Mapped[str] = mapped_column(String(50), nullable=False)
    content_markdown: Mapped[Optional[str]] = mapped_column(Text)
    content_html: Mapped[Optional[str]] = mapped_column(Text)
    content_pdf_path: Mapped[Optional[str]] = mapped_column(String(500))
    content_docx_path: Mapped[Optional[str]] = mapped_column(String(500))

    version: Mapped[int] = mapped_column(Integer, default=1)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    project: Mapped["Project"] = relationship(back_populates="documents")


class RegulatoryUpdate(Base):
    __tablename__ = "regulatory_updates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    council_name: Mapped[Optional[str]] = mapped_column(String(255), index=True)

    change_type: Mapped[Optional[str]] = mapped_column(String(50))
    summary: Mapped[Optional[str]] = mapped_column(Text)
    raw_diff: Mapped[Optional[str]] = mapped_column(Text)

    affected_permit_types: Mapped[Optional[dict]] = mapped_column(JSON, default=list)
    affected_projects: Mapped[Optional[dict]] = mapped_column(JSON, default=list)

    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    notified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

"""Initial migration — create all tables.

Revision ID: 001
Revises: None
Create Date: 2026-04-05
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSON

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Projects
    op.create_table(
        "projects",
        sa.Column("id", sa.Integer(), autoincrement=True, primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("address", sa.String(500)),
        sa.Column("council", sa.String(255), nullable=False),
        sa.Column("zoning", sa.String(50), nullable=False),
        sa.Column("lot_dp", sa.String(100)),
        sa.Column("project_type", sa.String(50), nullable=False),
        sa.Column("development_type", sa.String(50), nullable=False),
        sa.Column("gross_floor_area_m2", sa.Float()),
        sa.Column("height_m", sa.Float()),
        sa.Column("storeys", sa.Integer()),
        sa.Column("site_area_m2", sa.Float()),
        sa.Column("is_heritage_area", sa.Boolean(), default=False),
        sa.Column("is_flood_zone", sa.Boolean(), default=False),
        sa.Column("is_bushfire_zone", sa.Boolean(), default=False),
        sa.Column("is_coastal", sa.Boolean(), default=False),
        sa.Column("prev_land_use", sa.String(100)),
        sa.Column("veh_movements_per_day", sa.Integer()),
        sa.Column("near_noise_source", sa.Boolean(), default=False),
        sa.Column("owner_telegram_id", sa.String(100)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_projects_council", "projects", ["council"])

    # Permit Applications
    op.create_table(
        "permit_applications",
        sa.Column("id", sa.Integer(), autoincrement=True, primary_key=True),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("permit_type", sa.String(50), nullable=False),
        sa.Column("reference_number", sa.String(100)),
        sa.Column("status", sa.String(50), nullable=False, server_default="not_started"),
        sa.Column("lodgement_date", sa.DateTime(timezone=True)),
        sa.Column("target_determination_date", sa.DateTime(timezone=True)),
        sa.Column("actual_determination_date", sa.DateTime(timezone=True)),
        sa.Column("council_officer_name", sa.String(255)),
        sa.Column("council_officer_email", sa.String(255)),
        sa.Column("conditions", JSON, default=[]),
        sa.Column("documents_list", JSON, default=[]),
        sa.Column("status_history", JSON, default=[]),
        sa.Column("last_checked_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_permit_project_id", "permit_applications", ["project_id"])
    op.create_index("ix_permit_status", "permit_applications", ["status"])
    op.create_index("ix_permit_project_status", "permit_applications", ["project_id", "status"])

    # Documents
    op.create_table(
        "documents",
        sa.Column("id", sa.Integer(), autoincrement=True, primary_key=True),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("permit_id", sa.Integer()),
        sa.Column("doc_type", sa.String(50), nullable=False),
        sa.Column("content_markdown", sa.Text()),
        sa.Column("content_html", sa.Text()),
        sa.Column("content_pdf_path", sa.String(500)),
        sa.Column("content_docx_path", sa.String(500)),
        sa.Column("version", sa.Integer(), default=1),
        sa.Column("generated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_documents_project_id", "documents", ["project_id"])

    # Regulatory Updates
    op.create_table(
        "regulatory_updates",
        sa.Column("id", sa.Integer(), autoincrement=True, primary_key=True),
        sa.Column("source_url", sa.String(1000), nullable=False),
        sa.Column("source_name", sa.String(255), nullable=False),
        sa.Column("council_name", sa.String(255)),
        sa.Column("change_type", sa.String(50)),
        sa.Column("summary", sa.Text()),
        sa.Column("raw_diff", sa.Text()),
        sa.Column("affected_permit_types", JSON, default=[]),
        sa.Column("affected_projects", JSON, default=[]),
        sa.Column("detected_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("notified_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_regulatory_updates_council", "regulatory_updates", ["council_name"])


def downgrade() -> None:
    op.drop_table("regulatory_updates")
    op.drop_table("documents")
    op.drop_table("permit_applications")
    op.drop_table("projects")

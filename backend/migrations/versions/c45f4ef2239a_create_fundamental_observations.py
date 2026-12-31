"""create fundamental observations table

Revision ID: c45f4ef2239a
Revises: b720c4fe911a
Create Date: 2026-12-29 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c45f4ef2239a"
down_revision: Union[str, Sequence[str], None] = "b720c4fe911a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "fundamental_observations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("security_id", sa.Integer(), nullable=False),
        sa.Column("fiscal_period", sa.String(length=30), nullable=False),
        sa.Column("reported_date", sa.Date(), nullable=True),
        sa.Column("metric_name", sa.String(length=100), nullable=False),
        sa.Column("metric_value", sa.Numeric(precision=24, scale=6), nullable=False),
        sa.Column("currency", sa.String(length=3), server_default="NPR", nullable=False),
        sa.Column("provider_name", sa.String(length=100), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("length(trim(fiscal_period)) > 0", name="ck_fundamental_period_nonempty"),
        sa.CheckConstraint("length(trim(metric_name)) > 0", name="ck_fundamental_metric_nonempty"),
        sa.CheckConstraint("length(currency) = 3", name="ck_fundamental_currency_length"),
        sa.ForeignKeyConstraint(["security_id"], ["securities.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "security_id", "fiscal_period", "metric_name", "provider_name",
            name="uq_fundamental_provider_observation",
        ),
    )
    op.create_index(
        "ix_fundamental_security_period",
        "fundamental_observations",
        ["security_id", "fiscal_period"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_fundamental_security_period", table_name="fundamental_observations")
    op.drop_table("fundamental_observations")

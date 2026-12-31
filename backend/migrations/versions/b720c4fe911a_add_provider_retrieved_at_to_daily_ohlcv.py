"""add provider retrieval timestamp to daily OHLCV

Revision ID: b720c4fe911a
Revises: 83fc7a750dee
Create Date: 2026-12-27 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "b720c4fe911a"
down_revision: Union[str, Sequence[str], None] = "83fc7a750dee"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "daily_ohlcv",
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("daily_ohlcv", "retrieved_at")

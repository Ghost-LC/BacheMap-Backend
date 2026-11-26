"""RF-046: justificacion de la correccion administrativa en el historial.

Revision ID: a9f8e7d6c5b4
Revises: c3b54897a423
Create Date: 2026-11-09
"""
import sqlalchemy as sa
from alembic import op

revision = "a9f8e7d6c5b4"
down_revision = "c3b54897a423"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "historial_estados",
        sa.Column("justificacion", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("historial_estados", "justificacion")

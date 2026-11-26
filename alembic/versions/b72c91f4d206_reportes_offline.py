"""Identificador idempotente y fecha de captura para reportes sin conexión."""
import sqlalchemy as sa
from alembic import op

revision = "b72c91f4d206"
down_revision = "a9f8e7d6c5b4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("reportes", sa.Column("id_operacion", sa.String(36), nullable=True))
    op.add_column("reportes", sa.Column("fecha_captura", sa.DateTime(timezone=True), nullable=True))
    op.create_unique_constraint("uq_reporte_operacion", "reportes", ["id_reportante", "id_operacion"])


def downgrade() -> None:
    op.drop_constraint("uq_reporte_operacion", "reportes", type_="unique")
    op.drop_column("reportes", "fecha_captura")
    op.drop_column("reportes", "id_operacion")

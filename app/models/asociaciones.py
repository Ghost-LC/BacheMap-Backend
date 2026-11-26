"""Tablas de asociacion (relaciones muchos a muchos)."""
import sqlalchemy as sa

from ..core.database import Base

cuadrilla_integrantes = sa.Table(
    "cuadrilla_integrantes",
    Base.metadata,
    sa.Column(
        "id_cuadrilla",
        sa.Integer,
        sa.ForeignKey("cuadrillas.id_cuadrilla", ondelete="CASCADE"),
        primary_key=True,
    ),
    sa.Column(
        "id_usuario",
        sa.Integer,
        sa.ForeignKey("usuarios.id_usuario", ondelete="CASCADE"),
        primary_key=True,
    ),
)

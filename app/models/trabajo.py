"""Trabajo, Material y Cuadrilla (RF-020 a RF-027, RF-041)."""
from datetime import date, datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..core.database import Base


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


class Cuadrilla(Base):
    __tablename__ = "cuadrillas"

    id_cuadrilla: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120), unique=True)

    integrantes = relationship(
        "Usuario",
        secondary="cuadrilla_integrantes",
        back_populates="cuadrillas",
    )
    trabajos = relationship("Trabajo", back_populates="cuadrilla")


class Trabajo(Base):
    """Asignacion de reparacion: cuadrilla O trabajador, nunca ambos (DA-10)."""

    __tablename__ = "trabajos"
    __table_args__ = (
        CheckConstraint(
            "NOT (id_cuadrilla IS NOT NULL AND id_mantenimiento IS NOT NULL)",
            name="ck_trabajo_no_doble_asignacion",
        ),
    )

    id_trabajo: Mapped[int] = mapped_column(primary_key=True)
    id_reporte: Mapped[int] = mapped_column(
        ForeignKey("reportes.id_reporte", ondelete="CASCADE"),
        unique=True,
    )
    id_cuadrilla: Mapped[int | None] = mapped_column(
        ForeignKey("cuadrillas.id_cuadrilla", ondelete="SET NULL"), nullable=True
    )
    id_mantenimiento: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="SET NULL"), nullable=True
    )
    fecha_programada: Mapped[date | None] = mapped_column(Date, nullable=True)
    fecha_inicio: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    fecha_fin: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    descripcion_trabajo: Mapped[str | None] = mapped_column(Text, nullable=True)
    observaciones: Mapped[str | None] = mapped_column(Text, nullable=True)

    reporte = relationship("Reporte", back_populates="trabajo")
    cuadrilla = relationship("Cuadrilla", back_populates="trabajos")
    responsable = relationship("Usuario")
    materiales = relationship(
        "Material",
        back_populates="trabajo",
        cascade="all, delete-orphan",
    )


class Material(Base):
    __tablename__ = "materiales"

    id_material: Mapped[int] = mapped_column(primary_key=True)
    id_trabajo: Mapped[int] = mapped_column(
        ForeignKey("trabajos.id_trabajo", ondelete="CASCADE")
    )
    nombre: Mapped[str] = mapped_column(String(160))
    cantidad: Mapped[float] = mapped_column(Float)

    trabajo = relationship("Trabajo", back_populates="materiales")

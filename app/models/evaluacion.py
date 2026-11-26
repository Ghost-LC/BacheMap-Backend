"""Evaluacion y ReglaPriorizacion (RF-012 a RF-016, RF-045)."""
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..core.database import Base
from .enums import Nivel, NivelType, TipoRegla, TipoReglaType


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


class Evaluacion(Base):
    __tablename__ = "evaluaciones"

    id_evaluacion: Mapped[int] = mapped_column(primary_key=True)
    id_reporte: Mapped[int] = mapped_column(
        ForeignKey("reportes.id_reporte", ondelete="CASCADE"),
        unique=True,
    )
    id_inspector: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="RESTRICT")
    )
    gravedad: Mapped[Nivel] = mapped_column(NivelType, default=Nivel.MEDIA)
    prioridad: Mapped[Nivel] = mapped_column(NivelType, default=Nivel.MEDIA)
    urgente: Mapped[bool] = mapped_column(Boolean, default=False)
    riesgo_peatones: Mapped[bool] = mapped_column(Boolean, default=False)
    riesgo_ciclistas: Mapped[bool] = mapped_column(Boolean, default=False)
    riesgo_vehiculos: Mapped[bool] = mapped_column(Boolean, default=False)
    fecha_evaluacion: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_ahora
    )

    reporte = relationship("Reporte", back_populates="evaluacion")
    inspector = relationship("Usuario")


class ReglaPriorizacion(Base):
    __tablename__ = "reglas_priorizacion"

    id_regla: Mapped[int] = mapped_column(primary_key=True)
    # tipo: implementa RF-045 (regla de gravedad o de prioridad)
    tipo: Mapped[TipoRegla] = mapped_column(TipoReglaType, default=TipoRegla.GRAVEDAD)
    # condicion: JSON con los criterios de coincidencia
    condicion: Mapped[str] = mapped_column(Text)
    gravedad_resultante: Mapped[Nivel | None] = mapped_column(NivelType, nullable=True)
    prioridad_resultante: Mapped[Nivel | None] = mapped_column(NivelType, nullable=True)
    activa: Mapped[bool] = mapped_column(Boolean, default=True)

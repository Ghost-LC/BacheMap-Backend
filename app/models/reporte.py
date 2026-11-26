"""Reporte, Fotografia, CategoriaDano, Barrio e HistorialEstado."""
from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..core.database import Base
from .enums import (
    EstadoReporte,
    EstadoReporteType,
    RiesgoIndicado,
    RiesgoIndicadoType,
    TipoFoto,
    TipoFotoType,
)


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


class CategoriaDano(Base):
    __tablename__ = "categorias_dano"

    id_categoria: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120), unique=True)
    habilitada: Mapped[bool] = mapped_column(default=True)


class Barrio(Base):
    __tablename__ = "barrios"

    id_barrio: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120), unique=True)
    # Poligono como GeoJSON (RF-043); PostGIS lo consume con ST_GeomFromGeoJSON
    poligono: Mapped[str] = mapped_column(Text)

    def contiene_ubicacion(self, lat: float, lon: float) -> bool:
        """Logica de RF-044 (implementada en el servicio con PostGIS)."""
        raise NotImplementedError("Ver services/mapa (RF-044)")


class Reporte(Base):
    __tablename__ = "reportes"
    __table_args__ = (
        UniqueConstraint("id_reportante", "id_operacion", name="uq_reporte_operacion"),
    )

    id_reporte: Mapped[int] = mapped_column(primary_key=True)
    id_operacion: Mapped[str | None] = mapped_column(String(36), nullable=True)
    fecha_captura: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    descripcion: Mapped[str] = mapped_column(Text)
    fecha_hora: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_ahora)
    riesgo_indicado: Mapped[RiesgoIndicado] = mapped_column(
        RiesgoIndicadoType, default=RiesgoIndicado.NINGUNO
    )
    # Ubicacion final (RF-005) y coordenada original del GPS (RF-003)
    latitud: Mapped[float] = mapped_column(Float)
    longitud: Mapped[float] = mapped_column(Float)
    latitud_original: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitud_original: Mapped[float | None] = mapped_column(Float, nullable=True)
    precision_gps: Mapped[float | None] = mapped_column(Float, nullable=True)
    estado: Mapped[EstadoReporte] = mapped_column(
        EstadoReporteType, default=EstadoReporte.REPORTADO
    )
    justificacion: Mapped[str | None] = mapped_column(Text, nullable=True)

    id_reportante: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="RESTRICT")
    )
    id_categoria: Mapped[int] = mapped_column(
        ForeignKey("categorias_dano.id_categoria", ondelete="RESTRICT")
    )
    id_barrio: Mapped[int | None] = mapped_column(
        ForeignKey("barrios.id_barrio", ondelete="SET NULL"), nullable=True
    )

    reportante = relationship(
        "Usuario",
        back_populates="reportes",
        foreign_keys=[id_reportante],
    )
    categoria = relationship("CategoriaDano")
    barrio = relationship("Barrio")
    fotografias = relationship(
        "Fotografia",
        back_populates="reporte",
        cascade="all, delete-orphan",
        order_by="Fotografia.id_foto",
    )
    historial = relationship(
        "HistorialEstado",
        back_populates="reporte",
        cascade="all, delete-orphan",
        order_by="HistorialEstado.fecha_hora",
    )
    evaluacion = relationship(
        "Evaluacion",
        back_populates="reporte",
        uselist=False,
        cascade="all, delete-orphan",
    )
    trabajo = relationship(
        "Trabajo",
        back_populates="reporte",
        uselist=False,
        cascade="all, delete-orphan",
    )


class Fotografia(Base):
    __tablename__ = "fotografias"

    id_foto: Mapped[int] = mapped_column(primary_key=True)
    id_reporte: Mapped[int] = mapped_column(
        ForeignKey("reportes.id_reporte", ondelete="CASCADE")
    )
    archivo: Mapped[str] = mapped_column(String(300))
    fecha_registro: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_ahora
    )
    tipo: Mapped[TipoFoto] = mapped_column(TipoFotoType, default=TipoFoto.ORIGINAL)

    reporte = relationship("Reporte", back_populates="fotografias")


class HistorialEstado(Base):
    __tablename__ = "historial_estados"

    id_historial: Mapped[int] = mapped_column(primary_key=True)
    id_reporte: Mapped[int] = mapped_column(
        ForeignKey("reportes.id_reporte", ondelete="CASCADE")
    )
    estado_anterior: Mapped[EstadoReporte | None] = mapped_column(
        EstadoReporteType, nullable=True
    )
    estado_nuevo: Mapped[EstadoReporte] = mapped_column(EstadoReporteType)
    fecha_hora: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_ahora
    )
    id_usuario: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="RESTRICT")
    )
    # RF-046: justificacion de la correccion administrativa (I5)
    justificacion: Mapped[str | None] = mapped_column(Text, nullable=True)

    reporte = relationship("Reporte", back_populates="historial")
    usuario = relationship("Usuario")

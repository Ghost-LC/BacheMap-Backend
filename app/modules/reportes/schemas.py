"""Esquemas del M2 · Registro de reportes (RF-001 a RF-010)."""
from datetime import datetime

from pydantic import BaseModel, Field


class FotografiaOut(BaseModel):
    id_foto: int
    fecha_registro: datetime
    tipo: str
    url: str  # relativa; el servidor entrega los bytes (RF-008)

    model_config = {"from_attributes": True}


class ReporteOut(BaseModel):
    id_reporte: int
    descripcion: str
    fecha_hora: datetime
    fecha_captura: datetime | None = None
    riesgo_indicado: str
    latitud: float
    longitud: float
    latitud_original: float | None
    longitud_original: float | None
    precision_gps: float | None
    estado: str
    justificacion: str | None
    id_categoria: int
    categoria: str
    id_barrio: int | None
    barrio: str | None
    nombre_reportante: str | None = None  # solo visible a roles municipales
    fotografias: list[FotografiaOut] = []


class CategoriaVigente(BaseModel):
    """Catalogo que consume el formulario de reporte (RF-001, RF-042)."""

    id_categoria: int
    nombre: str

    model_config = {"from_attributes": True}


class ErroresValidacion(BaseModel):
    """RF-009: rechazo del envio con indicacion de los datos faltantes."""

    detalle: str
    faltantes: list[str] = Field(default_factory=list)

"""Esquemas del M3 · Evaluacion y priorizacion (RF-011 a RF-019)."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

NivelLiteral = Literal["BAJA", "MEDIA", "ALTA"]


class EvaluarIn(BaseModel):
    """RF-013/RF-014/RF-016: riesgos del inspector y confirmacion de valores."""

    riesgo_peatones: bool = False
    riesgo_ciclistas: bool = False
    riesgo_vehiculos: bool = False
    # Si no se envian, el sistema usa la propuesta (RF-012) y la deriva (RF-014)
    gravedad: NivelLiteral | None = None
    prioridad: NivelLiteral | None = None


class EvaluacionOut(BaseModel):
    id_evaluacion: int
    id_reporte: int
    gravedad: str
    prioridad: str
    urgente: bool
    riesgo_peatones: bool
    riesgo_ciclistas: bool
    riesgo_vehiculos: bool
    fecha_evaluacion: datetime

    model_config = {"from_attributes": True}


class PendienteOut(BaseModel):
    """RF-011: bandeja del inspector con la gravedad ya propuesta (RF-012)."""

    id_reporte: int
    descripcion: str
    fecha_hora: datetime
    categoria: str
    riesgo_indicado: str
    estado: str
    latitud: float
    longitud: float
    precision_gps: float | None
    cantidad_fotos: int
    gravedad_propuesta: str


class PropuestaOut(BaseModel):
    """RF-012/RF-014/RF-015: valores propuestos por el sistema."""

    gravedad_propuesta: str
    prioridad_propuesta: str
    urgente_propuesto: bool
    regla_aplicada: str | None


class JustificacionIn(BaseModel):
    """RF-018: el descarte exige justificacion."""

    justificacion: str = Field(min_length=4, max_length=1000)


class ResultadoIn(BaseModel):
    """RF-019: el cierre exige el resultado de la verificacion."""

    resultado: str = Field(min_length=4, max_length=1000)


class EstadoOut(BaseModel):
    mensaje: str
    id_reporte: int
    estado: str

"""Esquemas del M5 · Seguimiento de estado (RF-031, RF-046)."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

# Los 6 estados fijos de la ERF (DA-08) aceptados en una correccion
EstadoCorreccion = Literal[
    "REPORTADO",
    "PENDIENTE_REVISION",
    "APROBADO_INTERVENCION",
    "EN_REPARACION",
    "REPARADO",
    "CERRADO_DESCARTADO",
]


class CambioEstadoOut(BaseModel):
    """RF-030/RF-031: un movimiento del historial, con su justificacion."""

    estado_anterior: str | None
    estado_nuevo: str
    fecha_hora: datetime
    usuario: str
    justificacion: str | None = None


class CorreccionIn(BaseModel):
    """RF-046: el administrador corrige el estado; la justificacion es
    obligatoria (minimo 4 caracteres) y sin ella la API responde 422."""

    id_reporte: int
    estado: EstadoCorreccion
    justificacion: str = Field(min_length=4, max_length=1000)

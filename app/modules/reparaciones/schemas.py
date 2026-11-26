"""Esquemas del M4 · Gestion de reparaciones (RF-020 a RF-027, RF-041)."""
from datetime import date, datetime

from pydantic import BaseModel, Field


class IntegranteOut(BaseModel):
    id_usuario: int
    nombre: str
    correo: str


class CuadrillaIn(BaseModel):
    """RF-041: crear cuadrilla con integrantes (rol mantenimiento)."""

    nombre: str = Field(min_length=2, max_length=120)
    integrantes: list[int] = Field(default_factory=list)


class CuadrillaPatch(BaseModel):
    """RF-041: renombrar y/o reemplazar la lista de integrantes."""

    nombre: str | None = Field(default=None, min_length=2, max_length=120)
    integrantes: list[int] | None = None


class CuadrillaOut(BaseModel):
    id_cuadrilla: int
    nombre: str
    integrantes: list[IntegranteOut]


class AsignacionIn(BaseModel):
    """RF-020: a cuadrilla O a trabajador (DA-10), nunca ambos."""

    id_reporte: int
    id_cuadrilla: int | None = None
    id_mantenimiento: int | None = None
    fecha_programada: date | None = None  # RF-021


class FechaProgramadaIn(BaseModel):
    """RF-021: registrar o ajustar la fecha programada de intervencion."""

    fecha_programada: date | None = None


class MaterialIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=160)
    cantidad: float = Field(gt=0)


class DetalleTrabajoIn(BaseModel):
    """RF-024 (descripcion + materiales) y RF-026 (observaciones opcionales)."""

    descripcion_trabajo: str = Field(min_length=4, max_length=2000)
    observaciones: str | None = Field(default=None, max_length=1000)
    materiales: list[MaterialIn] = Field(default_factory=list)


class MaterialOut(BaseModel):
    nombre: str
    cantidad: float


class FotoOut(BaseModel):
    id_foto: int
    fecha_registro: datetime
    tipo: str
    url: str


class ReporteTrabajoOut(BaseModel):
    """RF-022: el reporte visible desde el trabajo (ubicacion, descripcion,
    fotografias, prioridad y fecha programada)."""

    id_reporte: int
    categoria: str
    descripcion: str
    fecha_hora: datetime
    estado: str
    latitud: float
    longitud: float
    prioridad: str | None
    urgente: bool | None
    fotografias: list[FotoOut]


class TrabajoOut(BaseModel):
    id_trabajo: int
    id_reporte: int
    id_cuadrilla: int | None
    cuadrilla: str | None
    id_mantenimiento: int | None
    responsable: str | None
    fecha_programada: date | None
    fecha_inicio: datetime | None
    fecha_fin: datetime | None
    descripcion_trabajo: str | None
    observaciones: str | None
    materiales: list[MaterialOut]
    reporte: ReporteTrabajoOut


class DisponibleOut(BaseModel):
    """RF-020: reportes aprobados para intervencion todavia sin asignar."""

    id_reporte: int
    categoria: str
    descripcion: str
    fecha_hora: datetime
    latitud: float
    longitud: float
    prioridad: str | None
    cantidad_fotos: int

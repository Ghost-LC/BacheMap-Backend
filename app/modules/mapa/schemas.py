"""Esquemas del M6 · Mapa (RF-032 a RF-035)."""
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class FotografiaMapa(BaseModel):
    id_foto: int
    url: str  # relativa; la app descarga los bytes con el token (RF-007/034)


class MarcadorMapa(BaseModel):
    """RF-032: un marcador del mapa.

    Nunca incluye datos del reportante (el ciudadano ve reportes ajenos
    sin esos datos) y trae descripcion + fotografias para el popup RF-034.
    """

    id_reporte: int
    latitud: float
    longitud: float
    estado: str
    fecha_hora: datetime
    descripcion: str
    id_categoria: int
    categoria: str
    id_barrio: int | None = None
    barrio: str | None = None
    fotografias: list[FotografiaMapa] = []


class SectorMapa(BaseModel):
    """RF-035: una de las tres zonas con mas reportes activos."""

    id_barrio: int
    nombre: str
    poligono: dict[str, Any]
    total_activos: int

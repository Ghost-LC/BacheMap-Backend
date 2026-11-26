"""M6 · Mapa de reportes — endpoints (RF-032 a RF-035)."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.deps import get_current_user
from ...models import Usuario
from . import service
from .schemas import MarcadorMapa, SectorMapa

router = APIRouter()

# Los 6 estados fijos de la ERF (DA-08) aceptados como filtro (RF-033)
EstadoFiltro = Literal[
    "REPORTADO",
    "PENDIENTE_REVISION",
    "APROBADO_INTERVENCION",
    "EN_REPARACION",
    "REPARADO",
    "CERRADO_DESCARTADO",
]


@router.get("/reportes", response_model=list[MarcadorMapa])
def marcadores(
    categoria_id: int | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    id_barrio: int | None = None,
    estado: EstadoFiltro | None = None,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_current_user),
):
    """RF-032 · Marcadores visibles para el rol de la sesion.

    RF-033 · Filtros por categoria, rango de fechas de registro, barrio y
    estado; con varios criterios activos se muestran solo los reportes que
    cumplen todos (422 si el estado no existe).
    """
    return service.marcadores(
        db,
        usuario,
        categoria_id=categoria_id,
        desde=desde,
        hasta=hasta,
        id_barrio=id_barrio,
        estado=estado,
    )


@router.get("/sectores", response_model=list[SectorMapa])
def sectores(
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    """RF-035 · Los tres barrios con mas reportes activos (resaltados)."""
    return service.sectores(db)

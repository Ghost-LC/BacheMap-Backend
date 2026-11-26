"""Acceso a datos del M6 · Mapa (RF-032 a RF-035)."""
from sqlalchemy import func
from sqlalchemy.orm import Session

from ...models import Barrio, EstadoReporte, Reporte


def reportes_filtrados(
    db: Session,
    *,
    categoria_id: int | None = None,
    desde=None,
    hasta=None,
    id_barrio: int | None = None,
    estado: EstadoReporte | None = None,
) -> list[Reporte]:
    """RF-033: los filtros se combinan con AND (solo se devuelven los
    reportes que cumplen todos los criterios activos).

    `desde` es inclusive y `hasta` exclusive; ambos limitan la fecha de
    registro (RF-002, columna fecha_hora).
    """
    consulta = db.query(Reporte)
    if categoria_id is not None:
        consulta = consulta.filter(Reporte.id_categoria == categoria_id)
    if id_barrio is not None:
        consulta = consulta.filter(Reporte.id_barrio == id_barrio)
    if estado is not None:
        consulta = consulta.filter(Reporte.estado == estado)
    if desde is not None:
        consulta = consulta.filter(Reporte.fecha_hora >= desde)
    if hasta is not None:
        consulta = consulta.filter(Reporte.fecha_hora < hasta)
    return consulta.order_by(Reporte.fecha_hora.desc()).limit(500).all()


def sectores(db: Session, limit: int = 3) -> list:
    """RF-035: barrios con mas reportes activos (ordenados desc).

    Activo = todo estado distinto de 'Reparado' y 'Cerrado/descartado'
    (regla de RF-035); se agrupa por barrio gracias a RF-044.
    """
    return (
        db.query(
            Barrio.id_barrio,
            Barrio.nombre,
            Barrio.poligono,
            func.count(Reporte.id_reporte).label("total_activos"),
        )
        .join(Reporte, Reporte.id_barrio == Barrio.id_barrio)
        .filter(
            Reporte.estado.notin_(
                [EstadoReporte.REPARADO, EstadoReporte.CERRADO_DESCARTADO]
            )
        )
        .group_by(Barrio.id_barrio)
        .order_by(func.count(Reporte.id_reporte).desc())
        .limit(limit)
        .all()
    )

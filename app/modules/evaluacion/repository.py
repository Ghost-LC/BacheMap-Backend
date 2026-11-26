"""Acceso a datos del modulo M3 (bandeja, evaluaciones y reglas)."""
from sqlalchemy.orm import Session

from ...models import (
    EstadoReporte,
    Evaluacion,
    ReglaPriorizacion,
    Reporte,
    TipoRegla,
)


def pendientes(db: Session) -> list[Reporte]:
    """RF-011: unicamente reportes en 'Pendiente de revision'."""
    return (
        db.query(Reporte)
        .filter(Reporte.estado == EstadoReporte.PENDIENTE_REVISION)
        .order_by(Reporte.fecha_hora)
        .all()
    )


def buscar_reporte(db: Session, id_reporte: int) -> Reporte | None:
    return db.get(Reporte, id_reporte)


def evaluacion_de(db: Session, id_reporte: int) -> Evaluacion | None:
    return (
        db.query(Evaluacion)
        .filter(Evaluacion.id_reporte == id_reporte)
        .first()
    )


def crear_o_actualizar(db: Session, evaluacion: Evaluacion) -> Evaluacion:
    db.add(evaluacion)
    db.commit()
    db.refresh(evaluacion)
    return evaluacion


def reglas_activas(db: Session, tipo: TipoRegla) -> list[ReglaPriorizacion]:
    return (
        db.query(ReglaPriorizacion)
        .filter(
            ReglaPriorizacion.tipo == tipo,
            ReglaPriorizacion.activa.is_(True),
        )
        .order_by(ReglaPriorizacion.id_regla)
        .all()
    )

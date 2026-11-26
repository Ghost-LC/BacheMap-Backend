"""Acceso a datos del M5: historial de estados (RF-030)."""
from sqlalchemy.orm import Session

from ...models import HistorialEstado, Reporte


def registrar_cambio(
    db: Session,
    reporte: Reporte,
    estado_anterior,
    estado_nuevo,
    id_usuario: int,
    justificacion: str | None = None,
) -> HistorialEstado:
    """RF-030: cada cambio queda con fecha, hora y usuario responsable.

    RF-046: si hubo justificacion (correccion administrativa o descarte),
    tambien queda registrada en el historial.
    """
    registro = HistorialEstado(
        id_reporte=reporte.id_reporte,
        estado_anterior=estado_anterior,
        estado_nuevo=estado_nuevo,
        id_usuario=id_usuario,
        justificacion=justificacion,
    )
    db.add(registro)
    db.flush()
    return registro


def historial_de(db: Session, id_reporte: int) -> list[HistorialEstado]:
    return (
        db.query(HistorialEstado)
        .filter(HistorialEstado.id_reporte == id_reporte)
        .order_by(HistorialEstado.fecha_hora)
        .all()
    )

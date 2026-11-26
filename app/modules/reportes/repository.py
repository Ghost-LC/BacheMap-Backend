"""Acceso a datos del modulo M2 (reportes y fotos)."""
from sqlalchemy.orm import Session

from ...models import Fotografia, Reporte


def crear_reporte(db: Session, reporte: Reporte) -> Reporte:
    db.add(reporte)
    db.flush()  # obtiene el id sin cerrar la transaccion
    return reporte


def agregar_foto(db: Session, foto: Fotografia) -> Fotografia:
    db.add(foto)
    db.flush()
    return foto


def buscar_reporte(db: Session, id_reporte: int) -> Reporte | None:
    return db.get(Reporte, id_reporte)


def buscar_foto(db: Session, id_foto: int) -> Fotografia | None:
    return db.get(Fotografia, id_foto)


def reportes_de(db: Session, id_ciudadano: int) -> list[Reporte]:
    return (
        db.query(Reporte)
        .filter(Reporte.id_reportante == id_ciudadano)
        .order_by(Reporte.fecha_hora.desc())
        .all()
    )

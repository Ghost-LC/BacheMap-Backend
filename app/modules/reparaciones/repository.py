"""Acceso a datos del modulo M4 (cuadrillas y trabajos)."""
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ...models import (
    Cuadrilla,
    EstadoReporte,
    Reporte,
    TipoRol,
    Trabajo,
    Usuario,
)


def trabajadores(db: Session) -> list[Usuario]:
    """RF-020: cuentas de mantenimiento habilitadas para asignar."""
    return (
        db.query(Usuario)
        .filter(
            Usuario.rol == TipoRol.MANTENIMIENTO,
            Usuario.habilitado.is_(True),
        )
        .order_by(Usuario.nombre)
        .all()
    )


def listar_cuadrillas(db: Session) -> list[Cuadrilla]:
    return db.query(Cuadrilla).order_by(Cuadrilla.nombre).all()


def buscar_cuadrilla(db: Session, id_cuadrilla: int) -> Cuadrilla | None:
    return db.get(Cuadrilla, id_cuadrilla)


def cuadrilla_por_nombre(db: Session, nombre: str) -> Cuadrilla | None:
    return db.query(Cuadrilla).filter(Cuadrilla.nombre == nombre).first()


def integrantes_de(db: Session, ids: list[int]) -> list[Usuario]:
    """RF-041: solo cuentas con rol mantenimiento integran cuadrillas."""
    if not ids:
        return []
    return (
        db.query(Usuario)
        .filter(
            Usuario.id_usuario.in_(ids),
            Usuario.rol == TipoRol.MANTENIMIENTO,
        )
        .all()
    )


def crear_cuadrilla(db: Session, cuadrilla: Cuadrilla) -> Cuadrilla:
    db.add(cuadrilla)
    db.commit()
    db.refresh(cuadrilla)
    return cuadrilla


def guardar(db: Session, objeto) -> None:
    db.commit()
    db.refresh(objeto)


def reportes_disponibles(db: Session) -> list[Reporte]:
    """RF-020: en 'Aprobado para intervencion' y sin trabajo asignado."""
    return (
        db.query(Reporte)
        .outerjoin(Trabajo, Trabajo.id_reporte == Reporte.id_reporte)
        .filter(
            Reporte.estado == EstadoReporte.APROBADO_INTERVENCION,
            Trabajo.id_trabajo.is_(None),
        )
        .order_by(Reporte.fecha_hora)
        .all()
    )


def trabajo_de_reporte(db: Session, id_reporte: int) -> Trabajo | None:
    return (
        db.query(Trabajo).filter(Trabajo.id_reporte == id_reporte).first()
    )


def buscar_trabajo(db: Session, id_trabajo: int) -> Trabajo | None:
    return db.get(Trabajo, id_trabajo)


def crear_trabajo(db: Session, trabajo: Trabajo) -> Trabajo:
    db.add(trabajo)
    db.flush()
    return trabajo


def trabajos_de(db: Session, usuario: Usuario) -> list[Trabajo]:
    """RF-022: los asignados a la persona o a sus cuadrillas; ningun otro."""
    condiciones = [Trabajo.id_mantenimiento == usuario.id_usuario]
    mis_cuadrillas = [c.id_cuadrilla for c in usuario.cuadrillas]
    if mis_cuadrillas:
        condiciones.append(Trabajo.id_cuadrilla.in_(mis_cuadrillas))
    return (
        db.query(Trabajo)
        .filter(or_(*condiciones))
        .order_by(Trabajo.fecha_programada.nulls_last(), Trabajo.id_trabajo)
        .all()
    )

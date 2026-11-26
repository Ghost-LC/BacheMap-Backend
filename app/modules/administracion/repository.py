"""Acceso a datos del modulo M7 (usuarios-personal y categorias)."""
from sqlalchemy.orm import Session

from ...models import CategoriaDano
from ...models.usuario import Usuario


def listar_personal(db: Session) -> list[Usuario]:
    """Todas las cuentas: el administrador gestiona usuarios (NU-A1).

    Crea cuentas solo de personal (RF-040), pero puede ver y deshabilitar
    cualquier cuenta, incluidas las de ciudadano (RF-037).
    """
    return db.query(Usuario).order_by(Usuario.id_usuario).all()


def buscar_correo(db: Session, correo: str) -> Usuario | None:
    """Validacion de correo unico contra cualquier cuenta (RF-036, RF-040)."""
    return db.query(Usuario).filter(Usuario.correo == correo.lower()).first()


def buscar_categoria(db: Session, id_categoria: int) -> CategoriaDano | None:
    return db.get(CategoriaDano, id_categoria)


def reglas(db: Session) -> list:
    from ...models import ReglaPriorizacion

    return db.query(ReglaPriorizacion).order_by(ReglaPriorizacion.id_regla).all()


def buscar_regla(db: Session, id_regla: int):
    from ...models import ReglaPriorizacion

    return db.get(ReglaPriorizacion, id_regla)


def categorias(db: Session) -> list[CategoriaDano]:
    return (
        db.query(CategoriaDano)
        .order_by(CategoriaDano.habilitada.desc(), CategoriaDano.id_categoria)
        .all()
    )


# --- RF-043 · Barrios -------------------------------------------------------


def barrios(db: Session) -> list:
    from ...models import Barrio

    return db.query(Barrio).order_by(Barrio.nombre).all()


def buscar_barrio(db: Session, id_barrio: int):
    from ...models import Barrio

    return db.get(Barrio, id_barrio)


def barrio_por_nombre(db: Session, nombre: str):
    from ...models import Barrio

    return db.query(Barrio).filter(Barrio.nombre == nombre).first()


def crear(db: Session, objeto) -> object:
    db.add(objeto)
    db.commit()
    db.refresh(objeto)
    return objeto


def guardar(db: Session, objeto) -> object:
    db.commit()
    db.refresh(objeto)
    return objeto

"""Acceso a datos del modulo M1 (consultas SQLAlchemy sobre `usuarios`)."""
from sqlalchemy.orm import Session

from ...models.usuario import Usuario


def buscar_por_correo(db: Session, correo: str) -> Usuario | None:
    return db.query(Usuario).filter(Usuario.correo == correo.lower()).first()


def buscar_por_id(db: Session, id_usuario: int) -> Usuario | None:
    return db.get(Usuario, id_usuario)


def crear(db: Session, usuario: Usuario) -> Usuario:
    db.add(usuario)
    db.commit()
    db.refresh(usuario)
    return usuario


def guardar(db: Session, usuario: Usuario) -> Usuario:
    db.commit()
    db.refresh(usuario)
    return usuario

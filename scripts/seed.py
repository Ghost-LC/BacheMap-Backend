"""Semilla inicial (ejecutar una sola vez): primera cuenta de admin y catalogo de categorias.

- RF-040: la primera cuenta de administrador viene precargada.
- RF-042: catalogo inicial (bache, acera rota, alcantarilla danada,
  senalizacion defectuosa, otro).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import CategoriaDano, TipoRol
from app.models.usuario import Administrador

CATEGOLAS_INICIALES = [
    "Bache",
    "Acera rota",
    "Alcantarilla danada",
    "Senalizacion defectuosa",
    "Otro",
]


def sembrar() -> None:
    db = SessionLocal()
    try:
        admin = (
            db.query(Administrador)
            .filter(Administrador.correo == "admin@baches.bo")
            .first()
        )
        if admin is None:
            admin = Administrador(
                nombre="Administrador",
                correo="admin@baches.bo",
                contrasena=hash_password("admin123"),
                rol=TipoRol.ADMINISTRADOR,
                habilitado=True,
            )
            db.add(admin)
            print("Creada cuenta precargada: admin@baches.bo / admin123")
        else:
            print("La cuenta de administrador ya existe")

        existentes = {c.nombre for c in db.query(CategoriaDano).all()}
        for nombre in CATEGOLAS_INICIALES:
            if nombre not in existentes:
                db.add(CategoriaDano(nombre=nombre, habilitada=True))
                print(f"Categoria creada: {nombre}")

        db.commit()
        print("Semilla completada.")
    finally:
        db.close()


if __name__ == "__main__":
    sembrar()

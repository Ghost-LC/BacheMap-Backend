"""Conexion a PostgreSQL y base declarativa de SQLAlchemy 2."""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings

settings = get_settings()

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Clase base de todos los modelos (una clase del diagrama por archivo)."""


def get_db():
    """Dependencia de FastAPI: sesion de base de datos por peticion."""
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()

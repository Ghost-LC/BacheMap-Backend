"""API de la aplicacion movil de reporte de baches y danos viales.

Arquitectura: monolito modular con capas (presentacion/negocio/datos/persistencia).
Los 7 modulos de la ERF (M1..M7) se registran aqui.
"""
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from . import models  # noqa: F401  (registra los modelos en el metadata)
from .core.config import get_settings
from .core.database import get_db
from .modules.acceso.router import router as acceso_router
from .modules.administracion.router import router as administracion_router
from .modules.evaluacion.router import router as evaluacion_router
from .modules.mapa.router import router as mapa_router
from .modules.reparaciones.router import router as reparaciones_router
from .modules.reportes.router import router as reportes_router
from .modules.seguimiento.router import router as seguimiento_router

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="ERF aplicada: 46 requisitos funcionales en 7 modulos.",
)

# CORS abierto en desarrollo (el cliente Flutter puede venir de cualquier origen)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Registro de los 7 modulos (M1..M7)
app.include_router(acceso_router, prefix="/api/acceso", tags=["M1 Acceso"])
app.include_router(reportes_router, prefix="/api/reportes", tags=["M2 Reportes"])
app.include_router(evaluacion_router, prefix="/api/evaluacion", tags=["M3 Evaluacion"])
app.include_router(
    reparaciones_router, prefix="/api/reparaciones", tags=["M4 Reparaciones"]
)
app.include_router(seguimiento_router, prefix="/api/seguimiento", tags=["M5 Seguimiento"])
app.include_router(mapa_router, prefix="/api/mapa", tags=["M6 Mapa"])
app.include_router(
    administracion_router, prefix="/api/administracion", tags=["M7 Administracion"]
)


@app.get("/api/salud", tags=["Sistema"])
@app.get("/health", include_in_schema=False)
def salud(db: Session = Depends(get_db)) -> dict:
    """Salud de la API y de la base de datos (usada por la app en pantalla de prueba)."""
    try:
        db.execute(text("SELECT 1"))
        estado_db = "ok"
    except Exception as exc:  # pragma: no cover
        estado_db = f"error: {exc.__class__.__name__}"
    return {
        "estado": "ok",
        "version": settings.app_version,
        "base_datos": estado_db,
        "postgis": _version_postgis(db),
    }


def _version_postgis(db: Session) -> str | None:
    try:
        return db.execute(text("SELECT PostGIS_Version()")).scalar()
    except Exception:
        return None

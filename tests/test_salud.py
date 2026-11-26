"""Pruebas de humo de la iteracion I0: la API arranca y conecta a la BD + PostGIS."""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_salud_devuelve_ok():
    response = client.get("/api/salud")
    assert response.status_code == 200
    data = response.json()
    assert data["estado"] == "ok"
    assert data["base_datos"] == "ok"
    assert data["postgis"] is not None


def test_los_7_modulos_estan_registrados():
    # FastAPI >= 0.162 expone el prefijo de cada router en include_context
    prefijos = {
        getattr(getattr(r, "include_context", None), "prefix", None)
        for r in app.routes
    }
    prefijos.discard(None)
    for esperado in (
        "/api/acceso",
        "/api/reportes",
        "/api/evaluacion",
        "/api/reparaciones",
        "/api/seguimiento",
        "/api/mapa",
        "/api/administracion",
    ):
        assert esperado in prefijos, f"Falta el modulo {esperado}"


def test_15_clases_del_diagrama_en_el_metadata():
    from app.core.database import Base

    nombres = set(Base.metadata.tables)
    esperadas = {
        "usuarios",
        "reportes",
        "fotografias",
        "categorias_dano",
        "barrios",
        "evaluaciones",
        "reglas_priorizacion",
        "trabajos",
        "materiales",
        "cuadrillas",
        "cuadrilla_integrantes",
        "historial_estados",
    }
    assert esperadas.issubset(nombres), f"Faltan tablas: {esperadas - nombres}"

"""Pruebas de la iteracion I3 · M3 Evaluacion y priorizacion (RF-011 a RF-019)
y RF-045 (reglas de priorizacion)."""
import json
import time

import pytest
from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.main import app
from app.models import EstadoReporte, Reporte

client = TestClient(app)

SUF = int(time.time() * 1000) % 1_000_000
CIUDADANO = f"test.eva.a{SUF}@correo.bo"
INSPECTOR = f"test.eva.insp{SUF}@correo.bo"
MANTENIMIENTO = f"test.eva.mant{SUF}@correo.bo"

FOTO = (b"\x89PNG\r\n\x1a\n" + b"prueba" * 20)
_ids_reglas: list[int] = []


def _login(correo: str, clave: str = "clave123") -> str:
    r = client.post("/api/acceso/login", json={"correo": correo, "contrasena": clave})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module", autouse=True)
def _preparar():
    """Usuarios de prueba + limpieza de reglas previas de estas pruebas."""
    r = client.post(
        "/api/acceso/registro",
        json={"nombre": "Ciudadano Eva", "correo": CIUDADANO, "contrasena": "clave123"},
    )
    assert r.status_code == 201, r.text

    admin = _login("admin@baches.bo", "admin123")
    # Limpieza de reglas de corridas anteriores (mismo condicion de prueba)
    db = SessionLocal()
    try:
        from app.models import ReglaPriorizacion

        db.query(ReglaPriorizacion).filter(
            ReglaPriorizacion.condicion.like("%Bache%")
        ).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()

    for correo, rol in (
        (INSPECTOR, "inspector"),
        (MANTENIMIENTO, "mantenimiento"),
    ):
        r = client.post(
            "/api/administracion/cuentas",
            json={"nombre": f"Personal {rol}", "correo": correo, "contrasena": "clave123", "rol": rol},
            headers=_auth(admin),
        )
        assert r.status_code == 201, r.text

    # RF-045: reglas de prueba
    r1 = client.post(
        "/api/administracion/reglas",
        json={
            "tipo": "GRAVEDAD",
            "condicion": {"categoria": "Bache", "riesgo": "VEHICULOS"},
            "gravedad_resultante": "ALTA",
        },
        headers=_auth(admin),
    )
    assert r1.status_code == 201, r1.text
    _ids_reglas.append(r1.json()["id_regla"])
    r2 = client.post(
        "/api/administracion/reglas",
        json={
            "tipo": "PRIORIDAD",
            "condicion": {"gravedad": "ALTA", "algun_riesgo": ["PEATONES", "CICLISTAS"]},
            "prioridad_resultante": "ALTA",
        },
        headers=_auth(admin),
    )
    assert r2.status_code == 201, r2.text
    _ids_reglas.append(r2.json()["id_regla"])
    yield admin

    # Limpieza
    for id_regla in _ids_reglas:
        client.patch(
            f"/api/administracion/reglas/{id_regla}",
            json={"activa": False},
            headers=_auth(admin),
        )


def _categoria_por_nombre(admin: str, nombre: str) -> int:
    r = client.get("/api/administracion/categorias", headers=_auth(admin))
    assert r.status_code == 200
    cat = next(c for c in r.json() if c["nombre"] == nombre)
    return cat["id_categoria"]


def _crear_reporte(admin: str, nombre_categoria: str = "Bache", riesgo: str = "VEHICULOS") -> dict:
    token = _login(CIUDADANO)
    cat = _categoria_por_nombre(admin, nombre_categoria)
    r = client.post(
        "/api/reportes",
        data={
            "categoria_id": str(cat),
            "descripcion": "Reporte para evaluacion",
            "latitud": "-21.5350",
            "longitud": "-64.7300",
            "riesgo": riesgo,
        },
        files=[("fotos", ("f.png", FOTO, "image/png"))],
        headers=_auth(token),
    )
    assert r.status_code == 201, r.text
    return r.json()


# --- RF-045 · Reglas ---------------------------------------------------------

def test_rf045_admin_crea_reglas(_preparar):
    admin = _preparar
    r = client.get("/api/administracion/reglas", headers=_auth(admin))
    assert r.status_code == 200
    tipos = {x["tipo"] for x in r.json()}
    assert {"GRAVEDAD", "PRIORIDAD"} <= tipos


def test_rf045_regla_con_claves_invalidas_rechazada(_preparar):
    admin = _preparar
    r = client.post(
        "/api/administracion/reglas",
        json={"tipo": "GRAVEDAD", "condicion": {"inexistente": 1}, "gravedad_resultante": "ALTA"},
        headers=_auth(admin),
    )
    assert r.status_code == 422


def test_rf045_ciudadano_no_configura_reglas(_preparar):
    token = _login(CIUDADANO)
    r = client.post(
        "/api/administracion/reglas",
        json={"tipo": "GRAVEDAD", "condicion": {}, "gravedad_resultante": "ALTA"},
        headers=_auth(token),
    )
    assert r.status_code == 403


# --- RF-011 · Bandeja de pendientes -----------------------------------------

def test_rf011_bandeja_solo_para_inspector(_preparar):
    token = _login(INSPECTOR)
    r = client.get("/api/evaluacion/pendientes", headers=_auth(token))
    assert r.status_code == 200
    assert all(p["estado"] == "PENDIENTE_REVISION" for p in r.json())

    ciudadano = _login(CIUDADANO)
    assert client.get("/api/evaluacion/pendientes", headers=_auth(ciudadano)).status_code == 403


def test_rf012_propuesta_de_gravedad_con_regla(_preparar):
    admin = _preparar
    reporte = _crear_reporte(admin, "Bache", "VEHICULOS")
    token = _login(INSPECTOR)
    r = client.get(f"/api/evaluacion/{reporte['id_reporte']}/propuesta", headers=_auth(token))
    assert r.status_code == 200
    datos = r.json()
    # Regla "Bache + VEHICULOS -> ALTA" (RF-045) y DA-07: sin riesgos, no es urgente
    assert datos["gravedad_propuesta"] == "ALTA"
    assert datos["prioridad_propuesta"] == "ALTA"
    assert datos["urgente_propuesto"] is False


def test_rf012_sin_regla_la_gravedad_es_media(_preparar):
    admin = _preparar
    reporte = _crear_reporte(admin, "Otro", "NINGUNO")  # no coincide con reglas
    token = _login(INSPECTOR)
    r = client.get(f"/api/evaluacion/{reporte['id_reporte']}/propuesta", headers=_auth(token))
    assert r.status_code == 200
    assert r.json()["gravedad_propuesta"] == "MEDIA"  # DA-06


# --- RF-013 / RF-014 / RF-015 / RF-016 · Evaluar -----------------------------

def test_rf013_a_015_evaluar_con_riesgos_y_urgencia(_preparar):
    admin = _preparar
    reporte = _crear_reporte(admin, "Bache", "VEHICULOS")
    token = _login(INSPECTOR)
    r = client.post(
        f"/api/evaluacion/{reporte['id_reporte']}/evaluar",
        json={"riesgo_peatones": True},
        headers=_auth(token),
    )
    assert r.status_code == 200, r.text
    datos = r.json()
    assert datos["riesgo_peatones"] is True
    assert datos["riesgo_ciclistas"] is False
    # RF-014: con gravedad ALTA + riesgo peatones, la regla de prioridad aplica
    assert datos["prioridad"] == "ALTA"
    # DA-07: ALTA + riesgo peatones -> urgente
    assert datos["urgente"] is True


def test_rf016_modificar_gravedad_recalcula_prioridad(_preparar):
    admin = _preparar
    reporte = _crear_reporte(admin, "Bache", "VEHICULOS")
    token = _login(INSPECTOR)
    r = client.post(
        f"/api/evaluacion/{reporte['id_reporte']}/evaluar",
        json={"riesgo_peatones": True, "gravedad": "BAJA"},
        headers=_auth(token),
    )
    assert r.status_code == 200, r.text
    datos = r.json()
    assert datos["gravedad"] == "BAJA"
    # La regla exige gravedad ALTA; al cambiarla, prioridad = gravedad (DA-06)
    assert datos["prioridad"] == "BAJA"
    assert datos["urgente"] is False


def test_evaluar_exige_estado_pendiente(_preparar):
    admin = _preparar
    reporte = _crear_reporte(admin)
    token = _login(INSPECTOR)
    assert client.post(
        f"/api/evaluacion/{reporte['id_reporte']}/aprobar",
        headers=_auth(token),
    ).status_code == 200
    # Ya aprobado: volver a evaluar -> conflicto
    r = client.post(
        f"/api/evaluacion/{reporte['id_reporte']}/evaluar",
        json={},
        headers=_auth(token),
    )
    assert r.status_code == 409


# --- Consulta de la evaluacion registrada ------------------------------------

def test_consulta_evaluacion_registrada(_preparar):
    admin = _preparar
    reporte = _crear_reporte(admin)
    token = _login(INSPECTOR)
    # Todavia no evaluado -> 404
    r = client.get(
        f"/api/evaluacion/{reporte['id_reporte']}/evaluacion", headers=_auth(token)
    )
    assert r.status_code == 404
    # Registrar y consultar
    client.post(
        f"/api/evaluacion/{reporte['id_reporte']}/evaluar",
        json={"riesgo_ciclistas": True},
        headers=_auth(token),
    )
    r = client.get(
        f"/api/evaluacion/{reporte['id_reporte']}/evaluacion", headers=_auth(token)
    )
    assert r.status_code == 200
    datos = r.json()
    assert datos["id_reporte"] == reporte["id_reporte"]
    assert datos["riesgo_ciclistas"] is True
    # El ciudadano no consulta evaluaciones (RF-039)
    ciudadano = _login(CIUDADANO)
    assert (
        client.get(
            f"/api/evaluacion/{reporte['id_reporte']}/evaluacion",
            headers=_auth(ciudadano),
        ).status_code
        == 403
    )


# --- RF-017 · Aprobacion ------------------------------------------------------

def test_rf017_aprobar_cambia_estado(_preparar):
    admin = _preparar
    reporte = _crear_reporte(admin)
    token = _login(INSPECTOR)
    r = client.post(f"/api/evaluacion/{reporte['id_reporte']}/aprobar", headers=_auth(token))
    assert r.status_code == 200
    assert r.json()["estado"] == "APROBADO_INTERVENCION"


def test_rf029_mantenimiento_no_aprueba(_preparar):
    admin = _preparar
    reporte = _crear_reporte(admin)
    token = _login(MANTENIMIENTO)
    r = client.post(f"/api/evaluacion/{reporte['id_reporte']}/aprobar", headers=_auth(token))
    assert r.status_code == 403


# --- RF-018 · Descarte ---------------------------------------------------------

def test_rf018_descarte_sin_justificacion_rechazado(_preparar):
    admin = _preparar
    reporte = _crear_reporte(admin)
    token = _login(INSPECTOR)
    r = client.post(
        f"/api/evaluacion/{reporte['id_reporte']}/descartar",
        json={"justificacion": ""},
        headers=_auth(token),
    )
    assert r.status_code == 422


def test_rf018_descarte_con_justificacion_guarda_estado(_preparar):
    admin = _preparar
    reporte = _crear_reporte(admin)
    token = _login(INSPECTOR)
    r = client.post(
        f"/api/evaluacion/{reporte['id_reporte']}/descartar",
        json={"justificacion": "No corresponde al municipio, es propiedad privada"},
        headers=_auth(token),
    )
    assert r.status_code == 200
    assert r.json()["estado"] == "CERRADO_DESCARTADO"
    # RF-031: la justificacion queda visible en el reporte
    ciudadano = _login(CIUDADANO)
    detalle = client.get(
        f"/api/reportes/{reporte['id_reporte']}", headers=_auth(ciudadano)
    ).json()
    assert detalle["estado"] == "CERRADO_DESCARTADO"
    assert "privada" in detalle["justificacion"]


# --- RF-019 · Cierre del reporte reparado --------------------------------------

def test_rf019_cerrar_requiere_estado_reparado(_preparar):
    admin = _preparar
    reporte = _crear_reporte(admin)
    token = _login(INSPECTOR)
    r = client.post(
        f"/api/evaluacion/{reporte['id_reporte']}/cerrar",
        json={"resultado": "Verificado correcto"},
        headers=_auth(token),
    )
    assert r.status_code == 409  # esta en Pendiente de revision, no Reparado


def test_rf019_cerrar_reporte_reparado(_preparar):
    admin = _preparar
    reporte = _crear_reporte(admin)
    # Prepara el estado Reparado (flujo de mantenimiento se prueba en I4)
    db = SessionLocal()
    try:
        obj = db.get(Reporte, reporte["id_reporte"])
        obj.estado = EstadoReporte.REPARADO
        db.commit()
    finally:
        db.close()

    token = _login(INSPECTOR)
    r = client.post(
        f"/api/evaluacion/{reporte['id_reporte']}/cerrar",
        json={"resultado": "Pavimento reparado y verificado"},
        headers=_auth(token),
    )
    assert r.status_code == 200
    assert r.json()["estado"] == "CERRADO_DESCARTADO"


# --- RF-030 · Historial -----------------------------------------------------

def test_rf030_los_cambios_quedan_registrados(_preparar):
    admin = _preparar
    reporte = _crear_reporte(admin)
    token = _login(INSPECTOR)
    client.post(f"/api/evaluacion/{reporte['id_reporte']}/aprobar", headers=_auth(token))

    db = SessionLocal()
    try:
        from app.models import HistorialEstado

        filas = (
            db.query(HistorialEstado)
            .filter(HistorialEstado.id_reporte == reporte["id_reporte"])
            .all()
        )
    finally:
        db.close()
    assert len(filas) >= 2  # creacion (automatica) + aprobacion
    assert filas[-1].estado_nuevo == EstadoReporte.APROBADO_INTERVENCION
    assert filas[-1].id_usuario is not None
    assert filas[-1].fecha_hora is not None

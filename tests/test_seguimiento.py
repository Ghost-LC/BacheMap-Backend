"""Pruebas de la iteracion I5 · M5 Seguimiento (RF-031, RF-046),
RF-043 (barrios), RF-044 (asociacion automatica) y el registro del
historial RF-030 sobre los cambios de estado."""
import time

import pytest
from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.main import app

client = TestClient(app)

SUF = int(time.time() * 1000) % 1_000_000
CIUDADANO = f"test.seg.a{SUF}@correo.bo"
OTRO = f"test.seg.b{SUF}@correo.bo"
INSPECTOR = f"test.seg.insp{SUF}@correo.bo"

FOTO = (b"\x89PNG\r\n\x1a\n" + b"prueba" * 20)

# Cuadrado alrededor del punto estandar de las pruebas (-21.5350, -64.7300):
# lon -64.74..-64.72, lat -21.54..-21.53 (anillo antihorario, GeoJSON [lon, lat])
POLIGONO_DENTRO = {
    "type": "Polygon",
    "coordinates": [
        [
            [-64.74, -21.54],
            [-64.72, -21.54],
            [-64.72, -21.53],
            [-64.74, -21.53],
            [-64.74, -21.54],
        ]
    ],
}
NOMBRE_BARRIO = f"Barrio Prueba I5 {SUF}"

_id_barrio: int | None = None


def _login(correo: str, clave: str = "clave123") -> str:
    r = client.post("/api/acceso/login", json={"correo": correo, "contrasena": clave})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _categoria(admin: str) -> int:
    r = client.get("/api/administracion/categorias", headers=_auth(admin))
    assert r.status_code == 200
    habilitadas = [c for c in r.json() if c["habilitada"]]
    assert habilitadas, "Debe existir al menos una categoria habilitada"
    return habilitadas[0]["id_categoria"]


def _crear_reporte(token: str, categoria_id: int, lat: str = "-21.5350",
                   lon: str = "-64.7300") -> dict:
    r = client.post(
        "/api/reportes",
        data={
            "categoria_id": str(categoria_id),
            "descripcion": "Reporte para la iteracion I5",
            "latitud": lat,
            "longitud": lon,
            "riesgo": "VEHICULOS",
        },
        files=[("fotos", ("f.png", FOTO, "image/png"))],
        headers=_auth(token),
    )
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture(scope="module", autouse=True)
def _preparar():
    """Ciudadanos, inspector y el barrio de prueba (RF-043/044)."""
    global _id_barrio

    for correo in (CIUDADANO, OTRO):
        r = client.post(
            "/api/acceso/registro",
            json={"nombre": f"Persona {correo[5]}", "correo": correo,
                  "contrasena": "clave123"},
        )
        assert r.status_code == 201, r.text

    admin = _login("admin@baches.bo", "admin123")
    r = client.post(
        "/api/administracion/cuentas",
        json={"nombre": "Inspector Seg", "correo": INSPECTOR,
              "contrasena": "clave123", "rol": "inspector"},
        headers=_auth(admin),
    )
    assert r.status_code == 201, r.text

    # Limpieza de barrios de corridas anteriores
    db = SessionLocal()
    try:
        from app.models import Barrio

        db.query(Barrio).filter(
            Barrio.nombre.like("Barrio Prueba I5%")
        ).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()

    r = client.post(
        "/api/administracion/barrios",
        json={"nombre": NOMBRE_BARRIO, "poligono": POLIGONO_DENTRO},
        headers=_auth(admin),
    )
    assert r.status_code == 201, r.text
    _id_barrio = r.json()["id_barrio"]

    yield admin

    # Limpieza: el FK de reportes es SET NULL, la baja siempre es posible
    client.delete(
        f"/api/administracion/barrios/{_id_barrio}", headers=_auth(admin)
    )


# --- RF-031 · Historial del ciudadano ---------------------------------------

def test_rf031_historial_del_reporte_propio(_preparar):
    admin = _preparar
    token = _login(CIUDADANO)
    reporte = _crear_reporte(token, _categoria(admin))

    r = client.get(
        f"/api/seguimiento/historial/{reporte['id_reporte']}",
        headers=_auth(token),
    )
    assert r.status_code == 200, r.text
    historial = r.json()
    assert len(historial) >= 1
    ultimo = historial[-1]
    # RF-010 + RF-030: el envio automatico Reportado -> Pendiente de revision
    assert ultimo["estado_anterior"] == "REPORTADO"
    assert ultimo["estado_nuevo"] == "PENDIENTE_REVISION"
    assert ultimo["usuario"], "El cambio debe indicar el usuario responsable"
    assert ultimo["fecha_hora"]


def test_rf031_historial_de_otro_ciudadano_prohibido(_preparar):
    admin = _preparar
    dueno = _login(CIUDADANO)
    ajeno = _login(OTRO)
    reporte = _crear_reporte(dueno, _categoria(admin))

    r = client.get(
        f"/api/seguimiento/historial/{reporte['id_reporte']}",
        headers=_auth(ajeno),
    )
    assert r.status_code == 403


def test_rf031_justificacion_del_descarte_en_historial(_preparar):
    admin = _preparar
    token = _login(CIUDADANO)
    inspector = _login(INSPECTOR)
    reporte = _crear_reporte(token, _categoria(admin))

    r = client.post(
        f"/api/evaluacion/{reporte['id_reporte']}/descartar",
        json={"justificacion": "No corresponde al municipio, es propiedad privada"},
        headers=_auth(inspector),
    )
    assert r.status_code == 200, r.text

    # RF-031: el ciudadano ve la justificacion en su reporte
    detalle = client.get(
        f"/api/reportes/{reporte['id_reporte']}", headers=_auth(token)
    ).json()
    assert detalle["estado"] == "CERRADO_DESCARTADO"
    assert "privada" in detalle["justificacion"]

    # RF-030/031: el historial conserva el cambio con su justificacion
    historial = client.get(
        f"/api/seguimiento/historial/{reporte['id_reporte']}",
        headers=_auth(token),
    ).json()
    ultimo = historial[-1]
    assert ultimo["estado_nuevo"] == "CERRADO_DESCARTADO"
    assert "privada" in (ultimo["justificacion"] or "")


# --- RF-043 · Barrios como poligonos GeoJSON --------------------------------

def test_rf043_listar_y_modificar_barrio(_preparar):
    admin = _preparar

    r = client.get("/api/administracion/barrios", headers=_auth(admin))
    assert r.status_code == 200
    assert any(b["nombre"] == NOMBRE_BARRIO for b in r.json())

    # El poligono viaja como objeto GeoJSON (no como texto)
    barrio = next(b for b in r.json() if b["nombre"] == NOMBRE_BARRIO)
    assert barrio["poligono"]["type"] == "Polygon"

    r = client.patch(
        f"/api/administracion/barrios/{barrio['id_barrio']}",
        json={"poligono": POLIGONO_DENTRO},
        headers=_auth(admin),
    )
    assert r.status_code == 200, r.text
    assert r.json()["poligono"]["type"] == "Polygon"


def test_rf043_validaciones_de_poligono_y_nombre(_preparar):
    admin = _preparar

    # type Point (no polygon) -> 422
    r = client.post(
        "/api/administracion/barrios",
        json={"nombre": f"Barrio Point {SUF}",
              "poligono": {"type": "Point", "coordinates": [-64.73, -21.53]}},
        headers=_auth(admin),
    )
    assert r.status_code == 422

    # coordinates ilegibles para PostGIS -> 400
    r = client.post(
        "/api/administracion/barrios",
        json={"nombre": f"Barrio Corrupto {SUF}",
              "poligono": {"type": "Polygon", "coordinates": "x"}},
        headers=_auth(admin),
    )
    assert r.status_code == 400

    # nombre duplicado -> 409
    r = client.post(
        "/api/administracion/barrios",
        json={"nombre": NOMBRE_BARRIO, "poligono": POLIGONO_DENTRO},
        headers=_auth(admin),
    )
    assert r.status_code == 409


def test_rf043_baja_de_barrio(_preparar):
    admin = _preparar

    r = client.post(
        "/api/administracion/barrios",
        json={"nombre": f"Barrio Efimero {SUF}", "poligono": POLIGONO_DENTRO},
        headers=_auth(admin),
    )
    assert r.status_code == 201, r.text
    id_efimero = r.json()["id_barrio"]

    r = client.delete(
        f"/api/administracion/barrios/{id_efimero}", headers=_auth(admin)
    )
    assert r.status_code == 204

    r = client.get("/api/administracion/barrios", headers=_auth(admin))
    assert all(b["id_barrio"] != id_efimero for b in r.json())


def test_rf043_solo_el_administrador_gestiona_barrios(_preparar):
    token = _login(CIUDADANO)

    r = client.post(
        "/api/administracion/barrios",
        json={"nombre": f"Barrio Indebido {SUF}", "poligono": POLIGONO_DENTRO},
        headers=_auth(token),
    )
    assert r.status_code == 403

    r = client.delete(
        f"/api/administracion/barrios/{_id_barrio}", headers=_auth(token)
    )
    assert r.status_code == 403

    # Cualquier rol autenticado si puede consultar (RF-043)
    r = client.get("/api/administracion/barrios", headers=_auth(token))
    assert r.status_code == 200


# --- RF-044 · Asociacion automatica reporte -> barrio ------------------------

def test_rf044_reporte_dentro_y_fuera_del_barrio(_preparar):
    admin = _preparar
    token = _login(CIUDADANO)
    cat = _categoria(admin)

    # Punto estandar (-21.5350, -64.7300): dentro del cuadrado del barrio
    dentro = _crear_reporte(token, cat)
    assert dentro["id_barrio"] == _id_barrio
    assert dentro["barrio"] == NOMBRE_BARRIO

    # La Paz (-16.4890, -68.1190): fuera de todo poligono registrado
    fuera = _crear_reporte(token, cat, lat="-16.4890", lon="-68.1190")
    assert fuera["id_barrio"] is None
    assert fuera["barrio"] is None


# --- RF-046 · Correccion administrativa con justificacion -------------------

def test_rf046_correccion_requiere_justificacion(_preparar):
    admin = _preparar
    token = _login(CIUDADANO)
    reporte = _crear_reporte(token, _categoria(admin))

    # Sin justificacion -> 422 (la validacion es del esquema)
    r = client.post(
        "/api/seguimiento/correccion",
        json={"id_reporte": reporte["id_reporte"], "estado": "REPARADO"},
        headers=_auth(admin),
    )
    assert r.status_code == 422

    # Justificacion demasiado corta -> 422
    r = client.post(
        "/api/seguimiento/correccion",
        json={"id_reporte": reporte["id_reporte"], "estado": "REPARADO",
              "justificacion": "ok"},
        headers=_auth(admin),
    )
    assert r.status_code == 422

    # Mismo estado vigente -> 409
    r = client.post(
        "/api/seguimiento/correccion",
        json={"id_reporte": reporte["id_reporte"],
              "estado": "PENDIENTE_REVISION",
              "justificacion": "Solo para provocar el conflicto de estado"},
        headers=_auth(admin),
    )
    assert r.status_code == 409


def test_rf046_correccion_admin_registra_historial(_preparar):
    admin = _preparar
    token = _login(CIUDADANO)
    reporte = _crear_reporte(token, _categoria(admin))
    justificacion = "Correccion I5: el estado real en campo es reparado"

    # Solo el administrador puede corregir (RF-046)
    r = client.post(
        "/api/seguimiento/correccion",
        json={"id_reporte": reporte["id_reporte"], "estado": "REPARADO",
              "justificacion": justificacion},
        headers=_auth(token),
    )
    assert r.status_code == 403

    # El admin corrige a un estado fuera de la tabla RF-029
    r = client.post(
        "/api/seguimiento/correccion",
        json={"id_reporte": reporte["id_reporte"], "estado": "REPARADO",
              "justificacion": justificacion},
        headers=_auth(admin),
    )
    assert r.status_code == 200, r.text
    assert r.json()["estado_nuevo"] == "REPARADO"
    assert justificacion in r.json()["justificacion"]

    # RF-028: un unico estado vigente en el reporte
    detalle = client.get(
        f"/api/reportes/{reporte['id_reporte']}", headers=_auth(admin)
    ).json()
    assert detalle["estado"] == "REPARADO"

    # RF-030/046: el historial registra el cambio con su justificacion
    historial = client.get(
        f"/api/seguimiento/historial/{reporte['id_reporte']}",
        headers=_auth(admin),
    ).json()
    ultimo = historial[-1]
    assert ultimo["estado_anterior"] == "PENDIENTE_REVISION"
    assert ultimo["estado_nuevo"] == "REPARADO"
    assert justificacion in ultimo["justificacion"]

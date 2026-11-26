"""Pruebas de la iteracion I2 · M2 Registro de reportes (RF-001 a RF-010)."""
import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

SUF = int(time.time() * 1000) % 1_000_000
CIUDADANO_A = f"test.rep.a{SUF}@correo.bo"
CIUDADANO_B = f"test.rep.b{SUF}@correo.bo"
INSPECTOR = f"test.rep.insp{SUF}@correo.bo"

# Imagen falsa: la validacion es por extension de archivo (RF-006)
FOTO = (b"\x89PNG\r\n\x1a\n" + b"contenido-de-prueba" * 10)


def _login(correo: str, clave: str = "clave123") -> str:
    r = client.post(
        "/api/acceso/login", json={"correo": correo, "contrasena": clave}
    )
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module", autouse=True)
def _preparar():
    """Crea dos ciudadanos, un inspector y obtiene el token del admin."""
    for correo in (CIUDADANO_A, CIUDADANO_B):
        r = client.post(
            "/api/acceso/registro",
            json={"nombre": f"Persona {correo[5]}", "correo": correo, "contrasena": "clave123"},
        )
        assert r.status_code == 201, r.text
    admin = _login("admin@baches.bo", "admin123")
    r = client.post(
        "/api/administracion/cuentas",
        json={"nombre": "Inspector Rep", "correo": INSPECTOR, "contrasena": "clave123", "rol": "inspector"},
        headers=_auth(admin),
    )
    assert r.status_code == 201, r.text
    yield


def _categoria_admin(admin_token: str) -> int:
    r = client.get("/api/administracion/categorias", headers=_auth(admin_token))
    assert r.status_code == 200
    habilitadas = [c for c in r.json() if c["habilitada"]]
    return habilitadas[0]["id_categoria"]


def _crear_reporte(token: str, categoria_id: int, fotos: int = 1, **extra):
    archivos = [
        ("fotos", (f"foto{i}.png", FOTO, "image/png")) for i in range(fotos)
    ]
    datos = {
        "categoria_id": str(categoria_id),
        "descripcion": extra.get("descripcion", "Bache grande en el centro"),
        "latitud": "-21.5350",
        "longitud": "-64.7300",
        "riesgo": extra.get("riesgo", "VEHICULOS"),
        "precision_gps": "18.5",
        "latitud_original": "-21.5351",
        "longitud_original": "-64.7301",
    }
    if "descripcion" in extra:
        datos["descripcion"] = extra["descripcion"]
    return client.post(
        "/api/reportes", data=datos, files=archivos, headers=_auth(token)
    )


# --- RF-010 · Creacion y estado inicial -----------------------------------

def test_rf010_crear_reporte_nace_pendiente_revision(_preparar):
    admin = _login("admin@baches.bo", "admin123")
    cat = _categoria_admin(admin)
    token = _login(CIUDADANO_A)
    r = _crear_reporte(token, cat)
    assert r.status_code == 201, r.text
    datos = r.json()
    assert datos["id_reporte"] > 0
    # RF-010 + RF-029: Reportado -> Pendiente de revision automatico
    assert datos["estado"] == "PENDIENTE_REVISION"
    assert datos["fecha_hora"]
    assert datos["nombre_reportante"]


# --- RF-006 / RF-007 · Fotografias -----------------------------------------

def test_rf006_una_a_cinco_fotos_aceptadas(_preparar):
    admin = _login("admin@baches.bo", "admin123")
    cat = _categoria_admin(admin)
    token = _login(CIUDADANO_A)
    r = _crear_reporte(token, cat, fotos=5)
    assert r.status_code == 201, r.text
    assert len(r.json()["fotografias"]) == 5


def test_rf006_sexta_foto_rechazada(_preparar):
    admin = _login("admin@baches.bo", "admin123")
    cat = _categoria_admin(admin)
    token = _login(CIUDADANO_A)
    r = _crear_reporte(token, cat, fotos=6)
    assert r.status_code == 400
    assert "Maximo 5" in r.json()["detail"]


def test_rf009_sin_fotografia_rechazado(_preparar):
    admin = _login("admin@baches.bo", "admin123")
    cat = _categoria_admin(admin)
    token = _login(CIUDADANO_A)
    r = _crear_reporte(token, cat, fotos=0)
    assert r.status_code == 400
    assert "fotografia" in r.json()["detail"]


# --- RF-009 · Datos obligatorios -------------------------------------------

def test_rf009_sin_descripcion_rechazado(_preparar):
    admin = _login("admin@baches.bo", "admin123")
    cat = _categoria_admin(admin)
    token = _login(CIUDADANO_A)
    r = _crear_reporte(token, cat, descripcion="   ")
    assert r.status_code == 400
    assert "descripcion" in r.json()["detail"]


def test_rf009_categoria_invalida_rechazada(_preparar):
    token = _login(CIUDADANO_A)
    r = _crear_reporte(token, 999999)
    assert r.status_code == 400


def test_rf006_formato_de_archivo_no_permitido(_preparar):
    admin = _login("admin@baches.bo", "admin123")
    cat = _categoria_admin(admin)
    token = _login(CIUDADANO_A)
    r = client.post(
        "/api/reportes",
        data={"categoria_id": str(cat), "descripcion": "x", "latitud": "-1", "longitud": "-1"},
        files=[("fotos", ("malicioso.exe", FOTO, "application/octet-stream"))],
        headers=_auth(token),
    )
    assert r.status_code == 400
    assert "Formato" in r.json()["detail"]


# --- RF-001 · Solo ciudadanos registran ------------------------------------

def test_rf001_inspector_no_registra_reportes(_preparar):
    admin = _login("admin@baches.bo", "admin123")
    cat = _categoria_admin(admin)
    token = _login(INSPECTOR)
    r = _crear_reporte(token, cat)
    assert r.status_code == 403


def test_rf001_sin_sesion_no_registra(_preparar):
    r = client.post("/api/reportes", data={"categoria_id": "1", "descripcion": "x", "latitud": "1", "longitud": "1"})
    assert r.status_code == 401


# --- RF-008 · Consulta de fotografias y fechas -------------------------------

def test_rf008_detalle_con_fotos_y_fechas(_preparar):
    admin = _login("admin@baches.bo", "admin123")
    cat = _categoria_admin(admin)
    token = _login(CIUDADANO_A)
    creado = _crear_reporte(token, cat, fotos=2).json()
    r = client.get(f"/api/reportes/{creado['id_reporte']}", headers=_auth(token))
    assert r.status_code == 200
    fotos = r.json()["fotografias"]
    assert len(fotos) == 2
    assert all(f["fecha_registro"] and f["tipo"] == "ORIGINAL" for f in fotos)
    assert fotos[0]["url"].startswith("/api/reportes/")


def test_rf008_descarga_de_fotografia(_preparar):
    admin = _login("admin@baches.bo", "admin123")
    cat = _categoria_admin(admin)
    token = _login(CIUDADANO_A)
    creado = _crear_reporte(token, cat, fotos=1).json()
    url = creado["fotografias"][0]["url"]
    r = client.get(url, headers=_auth(token))
    assert r.status_code == 200
    assert r.content.startswith(b"\x89PNG")


# --- Listado que alimenta "Mis reportes" --------------------------------
def test_listado_ciudadano_ve_los_suyos_y_municipal_ve_todos(_preparar):
    admin = _login("admin@baches.bo", "admin123")
    cat = _categoria_admin(admin)
    token_a = _login(CIUDADANO_A)
    token_b = _login(CIUDADANO_B)
    mio = _crear_reporte(token_a, cat).json()
    otro = _crear_reporte(token_b, cat).json()

    r = client.get("/api/reportes", headers=_auth(token_a))
    assert r.status_code == 200
    ids = [x["id_reporte"] for x in r.json()]
    assert mio["id_reporte"] in ids
    assert otro["id_reporte"] not in ids  # DA-12: no ve los reportes de otros

    insp = _login(INSPECTOR)
    r2 = client.get("/api/reportes", headers=_auth(insp))
    ids2 = [x["id_reporte"] for x in r2.json()]
    assert mio["id_reporte"] in ids2 and otro["id_reporte"] in ids2


def test_listado_requiere_sesion():
    assert client.get("/api/reportes").status_code == 401


def test_busqueda_por_texto_y_numero_respeta_la_propiedad(_preparar):
    cat = _categoria_admin(_login("admin@baches.bo", "admin123"))
    token_a = _login(CIUDADANO_A)
    token_b = _login(CIUDADANO_B)
    inspector = _login(INSPECTOR)
    termino = f"Busqueda{uuid4().hex}"
    propio = _crear_reporte(token_a, cat, descripcion=f"{termino} daño vial").json()
    ajeno = _crear_reporte(token_b, cat, descripcion=f"{termino} otro daño").json()

    def buscar(token, q):
        respuesta = client.get("/api/reportes", params={"q": q}, headers=_auth(token))
        assert respuesta.status_code == 200, respuesta.text
        return {reporte["id_reporte"] for reporte in respuesta.json()}

    assert buscar(token_a, termino.upper()) == {propio["id_reporte"]}
    assert buscar(inspector, termino) == {propio["id_reporte"], ajeno["id_reporte"]}
    assert buscar(token_a, f"#{ajeno['id_reporte']}") == set()
    assert propio["id_reporte"] in buscar(token_a, f"#{propio['id_reporte']}")
    assert propio["id_reporte"] in buscar(token_a, propio["categoria"])
    assert buscar(token_a, "9" * 120) == set()
    assert client.get("/api/reportes", params={"q": termino}).status_code == 401


def test_busqueda_trata_comodines_como_texto_literal(_preparar):
    cat = _categoria_admin(_login("admin@baches.bo", "admin123"))
    token = _login(CIUDADANO_A)
    termino = f"literal{uuid4().hex}"
    con_porcentaje = _crear_reporte(token, cat, descripcion=f"{termino}% prueba").json()
    _crear_reporte(token, cat, descripcion=f"{termino}X prueba")
    respuesta = client.get("/api/reportes", params={"q": f"{termino}%"},
                           headers=_auth(token))
    assert respuesta.status_code == 200
    assert [r["id_reporte"] for r in respuesta.json()] == [con_porcentaje["id_reporte"]]


# --- RF-032 / DA-12 · Visibilidad para otros ciudadanos ---------------------

def test_da12_otro_ciudadano_ve_sin_datos_del_reportante(_preparar):
    admin = _login("admin@baches.bo", "admin123")
    cat = _categoria_admin(admin)
    token_a = _login(CIUDADANO_A)
    token_b = _login(CIUDADANO_B)
    creado = _crear_reporte(token_a, cat).json()
    r = client.get(f"/api/reportes/{creado['id_reporte']}", headers=_auth(token_b))
    assert r.status_code == 200
    assert r.json()["nombre_reportante"] is None


def test_da12_inspector_ve_el_nombre_del_reportante(_preparar):
    admin = _login("admin@baches.bo", "admin123")
    cat = _categoria_admin(admin)
    token_a = _login(CIUDADANO_A)
    insp = _login(INSPECTOR)
    creado = _crear_reporte(token_a, cat).json()
    r = client.get(f"/api/reportes/{creado['id_reporte']}", headers=_auth(insp))
    assert r.status_code == 200
    assert r.json()["nombre_reportante"]


def test_reintento_offline_devuelve_el_mismo_reporte(_preparar):
    cat = _categoria_admin(_login("admin@baches.bo", "admin123"))
    token = _login(CIUDADANO_A)
    operacion = str(uuid4())
    datos = {
        "categoria_id": str(cat), "descripcion": "Reporte offline",
        "latitud": "-21.535", "longitud": "-64.730",
        "id_operacion": operacion, "fecha_captura": "2026-11-19T12:00:00Z",
    }
    def enviar():
        return client.post("/api/reportes", data=datos,
                           files=[("fotos", ("foto.png", FOTO, "image/png"))],
                           headers=_auth(token))
    primero, segundo = enviar(), enviar()
    assert primero.status_code == segundo.status_code == 201
    assert primero.json()["id_reporte"] == segundo.json()["id_reporte"]
    assert primero.json()["fecha_captura"] is not None
    assert len(segundo.json()["fotografias"]) == 1
    consulta = client.get(f"/api/reportes/operaciones/{operacion}", headers=_auth(token))
    assert consulta.status_code == 200
    assert consulta.json()["id_reporte"] == primero.json()["id_reporte"]
    ajena = client.get(f"/api/reportes/operaciones/{operacion}",
                       headers=_auth(_login(CIUDADANO_B)))
    assert ajena.status_code == 404


def test_operacion_offline_se_aisla_por_cuenta(_preparar):
    cat = _categoria_admin(_login("admin@baches.bo", "admin123"))
    operacion = str(uuid4())
    datos = {"categoria_id": str(cat), "descripcion": "Misma operación",
             "latitud": "-21.535", "longitud": "-64.730", "id_operacion": operacion}
    ids = []
    for correo in (CIUDADANO_A, CIUDADANO_B):
        respuesta = client.post(
            "/api/reportes", data=datos,
            files=[("fotos", ("foto.png", FOTO, "image/png"))],
            headers=_auth(_login(correo)),
        )
        assert respuesta.status_code == 201, respuesta.text
        ids.append(respuesta.json()["id_reporte"])
    assert ids[0] != ids[1]


def test_operacion_offline_uuid_invalido(_preparar):
    respuesta = client.post(
        "/api/reportes",
        data={"categoria_id": "1", "descripcion": "x", "latitud": "1",
              "longitud": "1", "id_operacion": "no-es-uuid"},
        headers=_auth(_login(CIUDADANO_A)),
    )
    assert respuesta.status_code == 422

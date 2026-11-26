"""Pruebas de la iteracion I1 · M1 Acceso y roles + M7 Administracion.

RF-036, RF-037, RF-038, RF-039, RF-040, RF-042.
"""
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

# Correos unicos por ejecucion para no colisionar con datos previos
SUF = int(time.time() * 1000) % 1_000_000
CIUDADANO = f"test.ciudadano{SUF}@correo.bo"
INSPECTOR = f"test.inspector{SUF}@correo.bo"
ADMIN = f"test.admin{SUF}@correo.bo"


def _registro_ciudadano() -> dict:
    r = client.post(
        "/api/acceso/registro",
        json={"nombre": "Test Ciudadano", "correo": CIUDADANO, "contrasena": "clave123"},
    )
    assert r.status_code == 201, r.text
    return r.json()


def _login(correo: str, contrasena: str) -> dict:
    r = client.post("/api/acceso/login", json={"correo": correo, "contrasena": contrasena})
    assert r.status_code == 200, r.text
    return r.json()


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module", autouse=True)
def _admin_prueba():
    """Token del administrador precargado (RF-040) para verificar RF-040/RF-042."""
    token = _login("admin@baches.bo", "admin123")["access_token"]
    yield token


# --- RF-036 · Registro ---------------------------------------------------

def test_rf036_registro_ciudadano():
    datos = _registro_ciudadano()
    assert datos["rol"] == "ciudadano"
    assert datos["correo"] == CIUDADANO


def test_rf036_correo_repetido_rechazado():
    r = client.post(
        "/api/acceso/registro",
        json={"nombre": "Otra Persona", "correo": CIUDADANO, "contrasena": "clave123"},
    )
    assert r.status_code == 409


def test_rf036_datos_incompletos_rechazados():
    r = client.post("/api/acceso/registro", json={"correo": "incompleto@x.bo"})
    assert r.status_code == 422


# --- RF-037 · Autenticacion ----------------------------------------------

def test_rf037_login_valido_devuelve_token():
    token = _login(CIUDADANO, "clave123")
    assert token["rol"] == "ciudadano"
    assert token["access_token"]


def test_rf037_password_incorrecta_rechazada():
    r = client.post(
        "/api/acceso/login", json={"correo": CIUDADANO, "contrasena": "incorrecta"}
    )
    assert r.status_code == 401


def test_rf037_cuenta_deshabilitada_no_accede():
    # Deshabilita el ciudadano, intenta entrar, rehabilita
    r = client.post("/api/acceso/login", json={"correo": "admin@baches.bo", "contrasena": "admin123"})
    assert r.status_code == 200
    admin_token = r.json()["access_token"]
    cuentas = client.get("/api/administracion/cuentas", headers=_auth(admin_token)).json()
    mia = next(c for c in cuentas if c["correo"] == CIUDADANO)
    client.patch(
        f"/api/administracion/cuentas/{mia['id_usuario']}/habilitacion",
        json={"habilitado": False},
        headers=_auth(admin_token),
    )
    r = client.post("/api/acceso/login", json={"correo": CIUDADANO, "contrasena": "clave123"})
    assert r.status_code == 403
    client.patch(
        f"/api/administracion/cuentas/{mia['id_usuario']}/habilitacion",
        json={"habilitado": True},
        headers=_auth(admin_token),
    )


# --- RF-038 · Recuperacion ------------------------------------------------

def test_rf038_recuperacion_y_nueva_contrasena():
    r = client.post("/api/acceso/recuperar", json={"correo": CIUDADANO})
    assert r.status_code == 200
    enlace = r.json().get("enlace_dev")
    assert enlace and "token=" in enlace
    token = enlace.split("token=")[1]
    r = client.post(
        "/api/acceso/restablecer",
        json={"token": token, "nueva_contrasena": "nuevaclave456"},
    )
    assert r.status_code == 200
    _login(CIUDADANO, "nuevaclave456")  # la nueva clave funciona
    # restaurar la clave original para el resto de pruebas
    r = client.post("/api/acceso/recuperar", json={"correo": CIUDADANO})
    token = r.json()["enlace_dev"].split("token=")[1]
    client.post(
        "/api/acceso/restablecer", json={"token": token, "nueva_contrasena": "clave123"}
    )


def test_rf038_correo_no_registrado_rechazado():
    r = client.post("/api/acceso/recuperar", json={"correo": "no.existe@correo.bo"})
    assert r.status_code == 404


# --- RF-039 · Control de acceso por rol -----------------------------------

def test_rf039_ciudadano_no_accede_a_administracion(_admin_prueba):
    token = _login(CIUDADANO, "clave123")["access_token"]
    r = client.get("/api/administracion/cuentas", headers=_auth(token))
    assert r.status_code == 403


def test_rf039_sin_token_no_accede():
    r = client.get("/api/administracion/cuentas")
    assert r.status_code == 401


def test_rf039_admin_si_accede(_admin_prueba):
    r = client.get("/api/administracion/cuentas", headers=_auth(_admin_prueba))
    assert r.status_code == 200


# --- RF-040 · Cuentas y roles ---------------------------------------------

def test_rf040_admin_crea_inspector(_admin_prueba):
    r = client.post(
        "/api/administracion/cuentas",
        json={"nombre": "Test Inspector", "correo": INSPECTOR, "contrasena": "clave123", "rol": "inspector"},
        headers=_auth(_admin_prueba),
    )
    assert r.status_code == 201, r.text
    assert r.json()["rol"] == "inspector"
    token = _login(INSPECTOR, "clave123")
    assert token["rol"] == "inspector"


def test_rf040_no_se_puede_crear_ciudadano_por_admin(_admin_prueba):
    r = client.post(
        "/api/administracion/cuentas",
        json={"nombre": "X", "correo": f"x{SUF}@correo.bo", "contrasena": "clave123", "rol": "ciudadano"},
        headers=_auth(_admin_prueba),
    )
    assert r.status_code == 422  # rol fuera del contrato permitido


# --- RF-042 · Categorias ---------------------------------------------------

def test_rf042_catalogo_requiere_sesion():
    r = client.get("/api/administracion/categorias")
    assert r.status_code == 401


def test_rf042_admin_crea_y_deshabilita_categoria(_admin_prueba):
    nombre = f"Categoria prueba {SUF}"
    r = client.post(
        "/api/administracion/categorias",
        json={"nombre": nombre},
        headers=_auth(_admin_prueba),
    )
    assert r.status_code == 201, r.text
    id_categoria = r.json()["id_categoria"]

    r = client.patch(
        f"/api/administracion/categorias/{id_categoria}",
        json={"habilitada": False},
        headers=_auth(_admin_prueba),
    )
    assert r.status_code == 200
    assert r.json()["habilitada"] is False


def test_rf042_ciudadano_no_gestiona_categorias(_admin_prueba):
    token = _login(CIUDADANO, "clave123")["access_token"]
    r = client.post(
        "/api/administracion/categorias",
        json={"nombre": f"Ilegal {SUF}"},
        headers=_auth(token),
    )
    assert r.status_code == 403

"""Pruebas de la iteracion I4 · M4 Gestion de reparaciones (RF-020 a RF-027)
y RF-041 (gestion de cuadrillas)."""
import time

import pytest
from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.main import app

client = TestClient(app)

SUF = int(time.time() * 1000) % 1_000_000
CIUDADANO = f"test.rep.a{SUF}@correo.bo"
INSPECTOR = f"test.rep.insp{SUF}@correo.bo"
MANT_1 = f"test.rep.mant1{SUF}@correo.bo"
MANT_2 = f"test.rep.mant2{SUF}@correo.bo"

FOTO = (b"\x89PNG\r\n\x1a\n" + b"prueba" * 20)


def _login(correo: str, clave: str = "clave123") -> str:
    r = client.post("/api/acceso/login", json={"correo": correo, "contrasena": clave})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _id_usuario(correo: str) -> int:
    r = client.post(
        "/api/acceso/login", json={"correo": correo, "contrasena": "clave123"}
    )
    return r.json()["id_usuario"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module", autouse=True)
def _preparar():
    """Ciudadano + inspector + dos trabajadores de mantenimiento."""
    r = client.post(
        "/api/acceso/registro",
        json={"nombre": "Ciudadano Rep", "correo": CIUDADANO, "contrasena": "clave123"},
    )
    assert r.status_code == 201, r.text

    admin = client.post(
        "/api/acceso/login",
        json={"correo": "admin@baches.bo", "contrasena": "admin123"},
    ).json()["access_token"]

    for correo, rol in (
        (INSPECTOR, "inspector"),
        (MANT_1, "mantenimiento"),
        (MANT_2, "mantenimiento"),
    ):
        r = client.post(
            "/api/administracion/cuentas",
            json={"nombre": f"Personal {rol}", "correo": correo,
                  "contrasena": "clave123", "rol": rol},
            headers=_auth(admin),
        )
        assert r.status_code == 201, r.text
    yield admin


def _categoria_id(admin: str) -> int:
    r = client.get("/api/administracion/categorias", headers=_auth(admin))
    return r.json()[0]["id_categoria"]


def _crear_reporte(admin: str) -> dict:
    token = _login(CIUDADANO)
    r = client.post(
        "/api/reportes",
        data={
            "categoria_id": str(_categoria_id(admin)),
            "descripcion": "Reporte para reparacion",
            "latitud": "-21.5350",
            "longitud": "-64.7300",
        },
        files=[("fotos", ("f.png", FOTO, "image/png"))],
        headers=_auth(token),
    )
    assert r.status_code == 201, r.text
    return r.json()


def _aprobado(admin: str) -> dict:
    """Reporte en 'Aprobado para intervencion' (RF-017)."""
    reporte = _crear_reporte(admin)
    insp = _login(INSPECTOR)
    r = client.post(
        f"/api/evaluacion/{reporte['id_reporte']}/aprobar", headers=_auth(insp)
    )
    assert r.status_code == 200, r.text
    return reporte


def _asignar(admin: str, **extra) -> dict:
    """Reporte aprobado ya asignado; devuelve la respuesta del trabajo."""
    reporte = _aprobado(admin)
    insp = _login(INSPECTOR)
    r = client.post(
        "/api/reparaciones/trabajos",
        json={"id_reporte": reporte["id_reporte"], **extra},
        headers=_auth(insp),
    )
    assert r.status_code == 201, r.text
    return r.json()


def _en_reparacion(admin: str, **extra) -> dict:
    """Trabajo iniciado (estado 'En reparacion', RF-023)."""
    trabajo = _asignar(admin, **extra)
    mant = _login(MANT_1)
    r = client.post(
        f"/api/reparaciones/trabajos/{trabajo['id_trabajo']}/iniciar",
        headers=_auth(mant),
    )
    assert r.status_code == 200, r.text
    return r.json()


# --- RF-041 · Gestion de cuadrillas ------------------------------------------

def test_rf041_admin_crea_edita_cuadrilla(_preparar):
    admin = _preparar
    nombre = f"Cuadrilla {SUF}"
    r = client.post(
        "/api/reparaciones/cuadrillas",
        json={"nombre": nombre, "integrantes": [_id_usuario(MANT_1)]},
        headers=_auth(admin),
    )
    assert r.status_code == 201, r.text
    cuadrilla = r.json()
    assert cuadrilla["nombre"] == nombre
    assert [i["correo"] for i in cuadrilla["integrantes"]] == [MANT_1]

    # Renombrar y reemplazar integrantes (RF-041)
    r = client.patch(
        f"/api/reparaciones/cuadrillas/{cuadrilla['id_cuadrilla']}",
        json={"nombre": f"{nombre} v2",
              "integrantes": [_id_usuario(MANT_1), _id_usuario(MANT_2)]},
        headers=_auth(admin),
    )
    assert r.status_code == 200, r.text
    assert len(r.json()["integrantes"]) == 2

    # El listado lo ven los roles municipales (RF-020/RF-041)
    insp = _login(INSPECTOR)
    r = client.get("/api/reparaciones/cuadrillas", headers=_auth(insp))
    assert r.status_code == 200
    assert any(c["id_cuadrilla"] == cuadrilla["id_cuadrilla"] for c in r.json())


def test_rf041_validaciones(_preparar):
    admin = _preparar
    # Un integrante debe ser rol mantenimiento
    r = client.post(
        "/api/reparaciones/cuadrillas",
        json={"nombre": f"Mala {SUF}", "integrantes": [_id_usuario(INSPECTOR)]},
        headers=_auth(admin),
    )
    assert r.status_code == 400
    # Nombre duplicado
    nombre = f"Dup {SUF}"
    payload = {"nombre": nombre, "integrantes": []}
    assert client.post(
        "/api/reparaciones/cuadrillas", json=payload, headers=_auth(admin)
    ).status_code == 201
    assert client.post(
        "/api/reparaciones/cuadrillas", json=payload, headers=_auth(admin)
    ).status_code == 400
    # Solo el administrador gestiona cuadrillas (RF-039)
    token = _login(INSPECTOR)
    assert client.post(
        "/api/reparaciones/cuadrillas", json=payload, headers=_auth(token)
    ).status_code == 403
    ciudadano = _login(CIUDADANO)
    assert client.post(
        "/api/reparaciones/cuadrillas", json=payload, headers=_auth(ciudadano)
    ).status_code == 403


# --- RF-020 · Asignacion ------------------------------------------------------

def test_rf020_asignar_a_cuadrilla(_preparar):
    admin = _preparar
    cuadrilla = client.post(
        "/api/reparaciones/cuadrillas",
        json={"nombre": f"Asig {SUF}", "integrantes": [_id_usuario(MANT_1)]},
        headers=_auth(admin),
    ).json()
    reporte = _aprobado(admin)
    insp = _login(INSPECTOR)
    r = client.post(
        "/api/reparaciones/trabajos",
        json={"id_reporte": reporte["id_reporte"],
              "id_cuadrilla": cuadrilla["id_cuadrilla"]},
        headers=_auth(insp),
    )
    assert r.status_code == 201, r.text
    assert r.json()["id_cuadrilla"] == cuadrilla["id_cuadrilla"]
    assert r.json()["id_mantenimiento"] is None  # DA-10: nunca ambos
    # Ya no aparece como disponible
    r = client.get("/api/reparaciones/disponibles", headers=_auth(insp))
    assert reporte["id_reporte"] not in [d["id_reporte"] for d in r.json()]


def test_rf020_asignar_a_trabajador(_preparar):
    admin = _preparar
    reporte = _aprobado(admin)
    insp = _login(INSPECTOR)
    r = client.post(
        "/api/reparaciones/trabajos",
        json={"id_reporte": reporte["id_reporte"],
              "id_mantenimiento": _id_usuario(MANT_1)},
        headers=_auth(insp),
    )
    assert r.status_code == 201, r.text
    assert r.json()["id_mantenimiento"] == _id_usuario(MANT_1)
    assert r.json()["id_cuadrilla"] is None


def test_rf020_da10_exactamente_un_destino(_preparar):
    admin = _preparar
    insp = _login(INSPECTOR)
    # Ambos destinos a la vez -> rechazado (DA-10)
    reporte = _aprobado(admin)
    r = client.post(
        "/api/reparaciones/trabajos",
        json={"id_reporte": reporte["id_reporte"], "id_cuadrilla": 1,
              "id_mantenimiento": _id_usuario(MANT_1)},
        headers=_auth(insp),
    )
    assert r.status_code == 400
    # Ningun destino -> rechazado
    reporte2 = _aprobado(admin)
    r = client.post(
        "/api/reparaciones/trabajos",
        json={"id_reporte": reporte2["id_reporte"]},
        headers=_auth(insp),
    )
    assert r.status_code == 400


def test_rf020_precondicion_y_sin_duplicado(_preparar):
    admin = _preparar
    insp = _login(INSPECTOR)
    # Precondicion: reporte debe estar 'Aprobado para intervencion'
    reporte = _crear_reporte(admin)  # queda en Pendiente de revision
    r = client.post(
        "/api/reparaciones/trabajos",
        json={"id_reporte": reporte["id_reporte"], "id_cuadrilla": 1},
        headers=_auth(insp),
    )
    assert r.status_code == 409
    # Una sola asignacion por reporte
    aprobado = _aprobado(admin)
    payload = {"id_reporte": aprobado["id_reporte"], "id_cuadrilla": 1}
    assert client.post(
        "/api/reparaciones/trabajos", json=payload, headers=_auth(insp)
    ).status_code == 201
    assert client.post(
        "/api/reparaciones/trabajos", json=payload, headers=_auth(insp)
    ).status_code == 409


def test_rf020_mantenimiento_no_asigna(_preparar):
    admin = _preparar
    reporte = _aprobado(admin)
    mant = _login(MANT_1)
    r = client.post(
        "/api/reparaciones/trabajos",
        json={"id_reporte": reporte["id_reporte"], "id_cuadrilla": 1},
        headers=_auth(mant),
    )
    assert r.status_code == 403  # RF-029: solo el inspector asigna


def test_rf020_listado_de_trabajadores(_preparar):
    """El inspector consulta las cuentas de mantenimiento para asignar."""
    insp = _login(INSPECTOR)
    r = client.get("/api/reparaciones/trabajadores", headers=_auth(insp))
    assert r.status_code == 200
    correos = [t["correo"] for t in r.json()]
    assert MANT_1 in correos and MANT_2 in correos
    assert INSPECTOR not in correos
    # RF-039: el ciudadano no la consulta
    assert client.get(
        "/api/reparaciones/trabajadores", headers=_auth(_login(CIUDADANO))
    ).status_code == 403


# --- RF-021 · Fecha programada ------------------------------------------------

def test_rf021_fecha_programada(_preparar):
    admin = _preparar
    reporte = _aprobado(admin)
    insp = _login(INSPECTOR)
    r = client.post(
        "/api/reparaciones/trabajos",
        json={"id_reporte": reporte["id_reporte"], "id_cuadrilla": 1,
              "fecha_programada": "2026-11-20"},
        headers=_auth(insp),
    )
    assert r.status_code == 201, r.text
    assert r.json()["fecha_programada"] == "2026-11-20"
    # Ajuste posterior de la fecha (RF-021)
    r = client.patch(
        f"/api/reparaciones/trabajos/{r.json()['id_trabajo']}",
        json={"fecha_programada": "2026-11-25"},
        headers=_auth(insp),
    )
    assert r.status_code == 200
    assert r.json()["fecha_programada"] == "2026-11-25"


# --- RF-022 · Consulta de trabajos asignados ---------------------------------

def test_rf022_listado_solo_lo_propio(_preparar):
    admin = _preparar
    # Trabajo directo para MANT_1
    reporte_directo = _aprobado(admin)
    insp = _login(INSPECTOR)
    client.post(
        "/api/reparaciones/trabajos",
        json={"id_reporte": reporte_directo["id_reporte"],
              "id_mantenimiento": _id_usuario(MANT_1)},
        headers=_auth(insp),
    )
    # Trabajo de cuadrilla que integra MANT_1
    cuadrilla = client.post(
        "/api/reparaciones/cuadrillas",
        json={"nombre": f"Escuadra {SUF}",
              "integrantes": [_id_usuario(MANT_1)]},
        headers=_auth(admin),
    ).json()
    reporte_cuadrilla = _aprobado(admin)
    client.post(
        "/api/reparaciones/trabajos",
        json={"id_reporte": reporte_cuadrilla["id_reporte"],
              "id_cuadrilla": cuadrilla["id_cuadrilla"]},
        headers=_auth(insp),
    )

    r1 = client.get("/api/reparaciones/mis-trabajos", headers=_auth(_login(MANT_1)))
    assert r1.status_code == 200
    vistos = [t["id_reporte"] for t in r1.json()]
    assert reporte_directo["id_reporte"] in vistos
    assert reporte_cuadrilla["id_reporte"] in vistos
    # RF-022: el listado trae ubicacion, descripcion, fotos, prioridad y fecha
    item = next(t for t in r1.json()
                if t["id_reporte"] == reporte_directo["id_reporte"])
    assert item["reporte"]["latitud"] is not None
    assert item["reporte"]["descripcion"]
    assert item["reporte"]["fotografias"]

    # MANT_2 (sin vinculo) no ve ninguno de los dos
    r2 = client.get("/api/reparaciones/mis-trabajos", headers=_auth(_login(MANT_2)))
    assert r2.status_code == 200
    vistos2 = [t["id_reporte"] for t in r2.json()]
    assert reporte_directo["id_reporte"] not in vistos2
    assert reporte_cuadrilla["id_reporte"] not in vistos2
    # RF-039: el ciudadano no consulta trabajos
    assert client.get(
        "/api/reparaciones/mis-trabajos", headers=_auth(_login(CIUDADANO))
    ).status_code == 403


# --- RF-023 · Inicio de la reparacion ----------------------------------------

def test_rf023_iniciar_cambia_estado(_preparar):
    admin = _preparar
    trabajo = _asignar(admin, id_mantenimiento=_id_usuario(MANT_1))
    mant = _login(MANT_1)
    r = client.post(
        f"/api/reparaciones/trabajos/{trabajo['id_trabajo']}/iniciar",
        headers=_auth(mant),
    )
    assert r.status_code == 200, r.text
    datos = r.json()
    assert datos["reporte"]["estado"] == "EN_REPARACION"
    assert datos["fecha_inicio"] is not None
    # Solo una vez: ya en reparacion -> conflicto
    r = client.post(
        f"/api/reparaciones/trabajos/{trabajo['id_trabajo']}/iniciar",
        headers=_auth(mant),
    )
    assert r.status_code == 409


def test_rf023_control_de_roles_y_pertenencia(_preparar):
    admin = _preparar
    # Trabajo asignado a MANT_1: MANT_2 no puede iniciarlo (RF-022/RF-029)
    trabajo = _asignar(admin, id_mantenimiento=_id_usuario(MANT_1))
    r = client.post(
        f"/api/reparaciones/trabajos/{trabajo['id_trabajo']}/iniciar",
        headers=_auth(_login(MANT_2)),
    )
    assert r.status_code == 403
    # El inspector no inicia reparaciones (RF-029)
    r = client.post(
        f"/api/reparaciones/trabajos/{trabajo['id_trabajo']}/iniciar",
        headers=_auth(_login(INSPECTOR)),
    )
    assert r.status_code == 403


# --- RF-024 / RF-026 · Trabajo, materiales y observaciones -------------------

def test_rf024_registra_trabajo_y_materiales(_preparar):
    admin = _preparar
    trabajo = _en_reparacion(admin, id_mantenimiento=_id_usuario(MANT_1))
    mant = _login(MANT_1)
    r = client.put(
        f"/api/reparaciones/trabajos/{trabajo['id_trabajo']}/detalle",
        json={
            "descripcion_trabajo": "Relleno del bache con mezcla asfaltica",
            "observaciones": "Se cerro una parte de la via",
            "materiales": [
                {"nombre": "Asfalto", "cantidad": 2.5},
                {"nombre": "Grava", "cantidad": 1},
            ],
        },
        headers=_auth(mant),
    )
    assert r.status_code == 200, r.text
    datos = r.json()
    assert datos["descripcion_trabajo"].startswith("Relleno")
    assert datos["observaciones"] == "Se cerro una parte de la via"  # RF-026
    assert len(datos["materiales"]) == 2
    assert datos["materiales"][0]["nombre"] == "Asfalto"


def test_rf024_solo_en_reparacion(_preparar):
    admin = _preparar
    # Asignado pero aun no iniciado -> 409
    trabajo = _asignar(admin, id_mantenimiento=_id_usuario(MANT_1))
    r = client.put(
        f"/api/reparaciones/trabajos/{trabajo['id_trabajo']}/detalle",
        json={"descripcion_trabajo": "Trabajo prematuro"},
        headers=_auth(_login(MANT_1)),
    )
    assert r.status_code == 409


# --- RF-025 · Fotografias posteriores ----------------------------------------

def test_rf025_fotos_posteriores_diferenciadas(_preparar):
    admin = _preparar
    trabajo = _en_reparacion(admin, id_mantenimiento=_id_usuario(MANT_1))
    mant = _login(MANT_1)
    url = f"/api/reparaciones/trabajos/{trabajo['id_trabajo']}/fotos"

    # Formato no permitido (RF-007) -> rechazado
    r = client.post(
        url, files=[("fotos", ("nota.txt", b"hola", "text/plain"))],
        headers=_auth(mant),
    )
    assert r.status_code == 400
    # Sin archivos -> validacion de FastAPI
    assert client.post(url, headers=_auth(mant)).status_code == 422

    # Dos fotos validas, quedan como POSTERIOR (diferentes de las originales)
    r = client.post(
        url,
        files=[
            ("fotos", ("antes.png", FOTO, "image/png")),
            ("fotos", ("despues.png", FOTO, "image/png")),
        ],
        headers=_auth(mant),
    )
    assert r.status_code == 200, r.text
    creadas = r.json()
    assert len(creadas) == 2
    assert all(f["tipo"] == "POSTERIOR" for f in creadas)
    # Se ven en el detalle del reporte junto a las originales
    detalle = client.get(
        f"/api/reportes/{trabajo['id_reporte']}",
        headers=_auth(_login(CIUDADANO)),
    ).json()
    tipos = {f["tipo"] for f in detalle["fotografias"]}
    assert tipos == {"ORIGINAL", "POSTERIOR"}


# --- RF-027 · Finalizacion del trabajo ---------------------------------------

def test_rf027_finalizar_exige_descripcion_y_foto(_preparar):
    admin = _preparar
    trabajo = _en_reparacion(admin, id_mantenimiento=_id_usuario(MANT_1))
    mant = _login(MANT_1)
    url = f"/api/reparaciones/trabajos/{trabajo['id_trabajo']}/finalizar"

    # Sin descripcion del trabajo (RF-024) -> rechazado
    r = client.post(url, headers=_auth(mant))
    assert r.status_code == 409
    assert "descripción" in r.json()["detail"]

    # Con descripcion pero sin fotografia posterior (RF-025) -> rechazado
    client.put(
        f"/api/reparaciones/trabajos/{trabajo['id_trabajo']}/detalle",
        json={"descripcion_trabajo": "Bache rellenado y compactado"},
        headers=_auth(mant),
    )
    r = client.post(url, headers=_auth(mant))
    assert r.status_code == 409
    assert "posterior" in r.json()["detail"]

    # Con ambas -> 'Reparado' con fecha de fin (RF-027)
    client.post(
        f"/api/reparaciones/trabajos/{trabajo['id_trabajo']}/fotos",
        files=[("fotos", ("listo.png", FOTO, "image/png"))],
        headers=_auth(mant),
    )
    r = client.post(url, headers=_auth(mant))
    assert r.status_code == 200, r.text
    datos = r.json()
    assert datos["reporte"]["estado"] == "REPARADO"
    assert datos["fecha_fin"] is not None


def test_rf027_inspector_no_finaliza(_preparar):
    admin = _preparar
    trabajo = _en_reparacion(admin, id_mantenimiento=_id_usuario(MANT_1))
    r = client.post(
        f"/api/reparaciones/trabajos/{trabajo['id_trabajo']}/finalizar",
        headers=_auth(_login(INSPECTOR)),
    )
    assert r.status_code == 403  # RF-029: solo mantenimiento finaliza


# --- RF-030 · El historial registra los cambios ------------------------------

def test_rf030_inicio_registrado_en_historial(_preparar):
    admin = _preparar
    trabajo = _asignar(admin, id_mantenimiento=_id_usuario(MANT_1))
    client.post(
        f"/api/reparaciones/trabajos/{trabajo['id_trabajo']}/iniciar",
        headers=_auth(_login(MANT_1)),
    )
    db = SessionLocal()
    try:
        from app.models import EstadoReporte, HistorialEstado

        filas = (
            db.query(HistorialEstado)
            .filter(HistorialEstado.id_reporte == trabajo["id_reporte"])
            .all()
        )
    finally:
        db.close()
    assert filas[-1].estado_nuevo == EstadoReporte.EN_REPARACION
    assert filas[-1].id_usuario is not None
    assert filas[-1].fecha_hora is not None

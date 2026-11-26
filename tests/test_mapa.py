"""Pruebas de la iteracion I6 · M6 Mapa (RF-032 a RF-035)."""
import time
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.main import app

client = TestClient(app)

SUF = int(time.time() * 1000) % 1_000_000
CIUDADANO_A = f"test.mapa.a{SUF}@correo.bo"
CIUDADANO_B = f"test.mapa.b{SUF}@correo.bo"
INSPECTOR = f"test.mapa.insp{SUF}@correo.bo"

FOTO = (b"\x89PNG\r\n\x1a\n" + b"prueba" * 20)

# 4 cuadrados en la banda lat -21.61..-21.60, lejos del punto estandar
# de las demas pruebas (-21.535, -64.73): ningun otro modulo los usa.
def _cuadrado(lon_min: float, lon_max: float) -> dict:
    return {
        "type": "Polygon",
        "coordinates": [
            [
                [lon_min, -21.61],
                [lon_max, -21.61],
                [lon_max, -21.60],
                [lon_min, -21.60],
                [lon_min, -21.61],
            ]
        ],
    }


_CUADRADO_1 = _cuadrado(-64.70, -64.69)
_CUADRADO_2 = _cuadrado(-64.68, -64.67)
_CUADRADO_3 = _cuadrado(-64.66, -64.65)
_CUADRADO_4 = _cuadrado(-64.64, -64.63)

_ids: dict[str, int] = {}
_id_barrio: dict[str, int] = {}
_nombre_barrio: dict[str, str] = {}
_cat1: int | None = None
_cat2: int | None = None


def _login(correo: str, clave: str = "clave123") -> str:
    r = client.post("/api/acceso/login", json={"correo": correo, "contrasena": clave})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _categorias(admin: str) -> tuple[int, int]:
    r = client.get("/api/administracion/categorias", headers=_auth(admin))
    assert r.status_code == 200
    habilitadas = [c for c in r.json() if c["habilitada"]]
    assert len(habilitadas) >= 2, "Se necesitan 2 categorias para RF-033"
    return habilitadas[0]["id_categoria"], habilitadas[1]["id_categoria"]


def _crear_reporte(token: str, categoria_id: int, lat: str, lon: str,
                   descripcion: str) -> int:
    r = client.post(
        "/api/reportes",
        data={
            "categoria_id": str(categoria_id),
            "descripcion": descripcion,
            "latitud": lat,
            "longitud": lon,
            "riesgo": "VEHICULOS",
        },
        files=[("fotos", ("f.png", FOTO, "image/png"))],
        headers=_auth(token),
    )
    assert r.status_code == 201, r.text
    return r.json()["id_reporte"]


def _corregir(admin: str, id_reporte: int, estado: str) -> None:
    """RF-046: el admin fija el estado necesario para las pruebas del mapa."""
    r = client.post(
        "/api/seguimiento/correccion",
        json={
            "id_reporte": id_reporte,
            "estado": estado,
            "justificacion": f"Ajuste de estado I6 para probar RF-035 ({estado})",
        },
        headers=_auth(admin),
    )
    assert r.status_code == 200, r.text


@pytest.fixture(scope="module", autouse=True)
def _preparar():
    """Usuarios, 4 sectores (barrios) y sus reportes con estados variados.

    Distribucion (activos = ni REPARADO ni CERRADO_DESCARTADO):
      Sector 1: 3 activos (r1 A, r2 B, r3 A) + r4 (B, descartado)
      Sector 2: 2 activos (r5 cat1, r6 cat2) + r7 (REPARADO)
      Sector 3: 1 activo  (r8)
      Sector 4: 0 activos (r9, r10 ambos CERRADO_DESCARTADO)
    """
    global _cat1, _cat2

    for correo in (CIUDADANO_A, CIUDADANO_B):
        r = client.post(
            "/api/acceso/registro",
            json={"nombre": f"Persona {correo[5]}", "correo": correo,
                  "contrasena": "clave123"},
        )
        assert r.status_code == 201, r.text

    admin = _login("admin@baches.bo", "admin123")
    r = client.post(
        "/api/administracion/cuentas",
        json={"nombre": "Inspector Mapa", "correo": INSPECTOR,
              "contrasena": "clave123", "rol": "inspector"},
        headers=_auth(admin),
    )
    assert r.status_code == 201, r.text

    _cat1, _cat2 = _categorias(admin)

    # Limpieza de sectores de corridas anteriores (I6 y sobras de I5)
    db = SessionLocal()
    try:
        from app.models import Barrio

        db.query(Barrio).filter(
            Barrio.nombre.like("Sector %I6%") | Barrio.nombre.like("Barrio Prueba I5%")
        ).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()

    # Los 4 sectores (RF-044 los asocia automaticamente por poligono)
    for clave, cuadrado in (
        ("s1", _CUADRADO_1),
        ("s2", _CUADRADO_2),
        ("s3", _CUADRADO_3),
        ("s4", _CUADRADO_4),
    ):
        nombre = f"Sector {clave.upper()} prueba I6 {SUF}"
        r = client.post(
            "/api/administracion/barrios",
            json={"nombre": nombre, "poligono": cuadrado},
            headers=_auth(admin),
        )
        assert r.status_code == 201, r.text
        _id_barrio[clave] = r.json()["id_barrio"]
        _nombre_barrio[clave] = nombre

    token_a = _login(CIUDADANO_A)
    token_b = _login(CIUDADANO_B)

    def punto(clave: str) -> tuple[str, str]:
        lon_min = {"s1": -64.70, "s2": -64.68, "s3": -64.66, "s4": -64.64}[clave]
        return "-21.6050", str(lon_min + 0.005)

    # Sector 1: 3 activos + 1 descartado
    _ids["r1"] = _crear_reporte(token_a, _cat1, *punto("s1"), "Bache sector 1 A")
    _ids["r2"] = _crear_reporte(token_b, _cat1, *punto("s1"), "Bache sector 1 B")
    _ids["r3"] = _crear_reporte(token_a, _cat1, *punto("s1"), "Bache sector 1 C")
    _ids["r4"] = _crear_reporte(token_b, _cat1, *punto("s1"), "Descartado sector 1")

    # Sector 2: 2 activos (una de otra categoria) + 1 reparado
    _ids["r5"] = _crear_reporte(token_a, _cat1, *punto("s2"), "Bache sector 2")
    _ids["r6"] = _crear_reporte(token_a, _cat2, *punto("s2"), "Dano distinto sector 2")
    _ids["r7"] = _crear_reporte(token_a, _cat1, *punto("s2"), "Reparado sector 2")

    # Sector 3: 1 activo
    _ids["r8"] = _crear_reporte(token_a, _cat1, *punto("s3"), "Bache sector 3")

    # Sector 4: 2 cerrados (0 activos -> no debe salir en sectores)
    _ids["r9"] = _crear_reporte(token_a, _cat1, *punto("s4"), "Cerrado sector 4")
    _ids["r10"] = _crear_reporte(token_a, _cat1, *punto("s4"), "Descartado sector 4")

    # Estados finales: r4 descartado (inspector, RF-018); r7 reparado;
    # r9/r10 cerrados (correccion admin RF-046)
    inspector = _login(INSPECTOR)
    r = client.post(
        f"/api/evaluacion/{_ids['r4']}/descartar",
        json={"justificacion": "No corresponde al municipio (prueba I6)"},
        headers=_auth(inspector),
    )
    assert r.status_code == 200, r.text
    _corregir(admin, _ids["r7"], "REPARADO")
    _corregir(admin, _ids["r9"], "CERRADO_DESCARTADO")
    _corregir(admin, _ids["r10"], "CERRADO_DESCARTADO")

    yield admin

    # Limpieza: los reportes quedan sin barrio (FK SET NULL)
    for clave in ("s1", "s2", "s3", "s4"):
        client.delete(
            f"/api/administracion/barrios/{_id_barrio[clave]}",
            headers=_auth(admin),
        )


def _ids_en(token: str, **params) -> set[int]:
    r = client.get("/api/mapa/reportes", params=params, headers=_auth(token))
    assert r.status_code == 200, r.text
    return {m["id_reporte"] for m in r.json()}


# --- RF-032 · Visualizacion segun el rol -------------------------------------

def test_rf032_marcadores_segun_rol(_preparar):
    admin = _preparar
    token_a = _login(CIUDADANO_A)
    token_b = _login(CIUDADANO_B)
    inspector = _login(INSPECTOR)

    # Sin sesion -> 401
    assert client.get("/api/mapa/reportes").status_code == 401

    # Conteos exactos dentro del Sector 1 (filtro barrio aislado)
    vistos_a = _ids_en(token_a, id_barrio=_id_barrio["s1"])
    vistos_b = _ids_en(token_b, id_barrio=_id_barrio["s1"])
    vistos_i = _ids_en(inspector, id_barrio=_id_barrio["s1"])

    assert vistos_a == {_ids["r1"], _ids["r2"], _ids["r3"]}
    assert vistos_b == {_ids["r1"], _ids["r2"], _ids["r3"], _ids["r4"]}
    assert vistos_i == vistos_b  # el municipal ve todos, tambien el descartado

    # Sin datos del reportante en ningun marcador
    r = client.get(
        "/api/mapa/reportes",
        params={"id_barrio": _id_barrio["s1"]},
        headers=_auth(inspector),
    )
    for marcador in r.json():
        assert not any("reportante" in clave for clave in marcador), marcador


# --- RF-033 · Filtrado --------------------------------------------------------

def test_rf033_filtro_por_categoria_y_barrio(_preparar):
    token_a = _login(CIUDADANO_A)

    # Categoria 2 + Sector 2 -> solo el reporte de esa categoria
    assert _ids_en(token_a, categoria_id=_cat2, id_barrio=_id_barrio["s2"]) == {
        _ids["r6"]
    }
    # Categoria 1 + Sector 2 -> los otros dos (el de categoria 2 se excluye)
    assert _ids_en(token_a, categoria_id=_cat1, id_barrio=_id_barrio["s2"]) == {
        _ids["r5"],
        _ids["r7"],
    }
    # Barrio solo
    assert _ids_en(token_a, id_barrio=_id_barrio["s3"]) == {_ids["r8"]}
    # Estado inexistente -> 422
    r = client.get(
        "/api/mapa/reportes",
        params={"estado": "INVENTADO"},
        headers=_auth(token_a),
    )
    assert r.status_code == 422


def test_rf033_filtro_fecha_estado_y_combinacion(_preparar):
    token_a = _login(CIUDADANO_A)
    hoy = datetime.now(timezone.utc).date()

    # Rango de fechas que incluye el dia de registro (RF-002)
    assert _ids_en(
        token_a,
        id_barrio=_id_barrio["s1"],
        desde=str(hoy - timedelta(days=1)),
        hasta=str(hoy),
    ) == {_ids["r1"], _ids["r2"], _ids["r3"]}

    # Rango futuro -> sin resultados
    assert _ids_en(
        token_a,
        id_barrio=_id_barrio["s1"],
        desde=str(hoy + timedelta(days=7)),
        hasta=str(hoy + timedelta(days=8)),
    ) == set()

    # Estado REPARADO + Sector 2
    assert _ids_en(
        token_a, id_barrio=_id_barrio["s2"], estado="REPARADO"
    ) == {_ids["r7"]}

    # Combinacion AND de 4 criterios -> exactamente los que cumplen todos
    assert _ids_en(
        token_a,
        categoria_id=_cat1,
        id_barrio=_id_barrio["s1"],
        estado="PENDIENTE_REVISION",
        desde=str(hoy - timedelta(days=1)),
        hasta=str(hoy),
    ) == {_ids["r1"], _ids["r2"], _ids["r3"]}

    # Agregar un criterio mas que nadie cumple -> vacio (AND estricto)
    assert _ids_en(
        token_a,
        categoria_id=_cat1,
        id_barrio=_id_barrio["s1"],
        estado="REPARADO",
        desde=str(hoy - timedelta(days=1)),
        hasta=str(hoy),
    ) == set()


# --- RF-034 · Fotografias y descripcion desde el mapa -------------------------

def test_rf034_descripcion_y_fotografias_en_el_marcador(_preparar):
    admin = _preparar
    r = client.get(
        "/api/mapa/reportes",
        params={"id_barrio": _id_barrio["s1"]},
        headers=_auth(admin),
    )
    assert r.status_code == 200
    marcador = next(
        m for m in r.json() if m["id_reporte"] == _ids["r1"]
    )

    # Descripcion y datos basicos presentes
    assert marcador["descripcion"] == "Bache sector 1 A"
    assert marcador["categoria"]
    assert marcador["estado"] == "PENDIENTE_REVISION"
    assert marcador["fecha_hora"]
    assert marcador["barrio"] == _nombre_barrio["s1"]

    # Fotografias con su URL (RF-007) para el popup del mapa
    fotos = marcador["fotografias"]
    assert len(fotos) >= 1
    assert (
        fotos[0]["url"]
        == f"/api/reportes/{_ids['r1']}/fotografias/{fotos[0]['id_foto']}"
    )
    rfoto = client.get(fotos[0]["url"], headers=_auth(admin))
    assert rfoto.status_code == 200
    assert rfoto.content == FOTO


# --- RF-035 · Sectores de mayor concentracion --------------------------------

def test_rf035_los_tres_sectores_con_mas_activos(_preparar):
    admin = _preparar
    r = client.get("/api/mapa/sectores", headers=_auth(admin))
    assert r.status_code == 200
    sectores = r.json()

    # Exactamente 3 zonas, ordenadas por conteo desc: 3, 2, 1
    assert len(sectores) == 3
    assert [s["nombre"] for s in sectores] == [
        _nombre_barrio["s1"],
        _nombre_barrio["s2"],
        _nombre_barrio["s3"],
    ]
    assert [s["total_activos"] for s in sectores] == [3, 2, 1]

    # El sector 4 (solo reportes cerrados/descartados) no cuenta como activo
    assert all(s["id_barrio"] != _id_barrio["s4"] for s in sectores)

    # Cada sector trae su poligono GeoJSON para resaltarlo en el mapa
    for s in sectores:
        assert s["poligono"]["type"] == "Polygon"
        assert s["poligono"]["coordinates"]

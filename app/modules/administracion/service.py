"""Reglas de negocio del M7 · Administracion (RF-040, RF-042)."""
from fastapi import HTTPException, status

from ...core.security import hash_password
from ...models import CategoriaDano, TipoRol
from ...models.usuario import Administrador, Inspector, PersonalMantenimiento, Usuario
from . import repository
from .schemas import CategoriaIn, CategoriaPatch, CrearCuentaIn, HabilitacionIn

_CLASES_POR_ROL = {
    TipoRol.INSPECTOR: Inspector,
    TipoRol.MANTENIMIENTO: PersonalMantenimiento,
    TipoRol.ADMINISTRADOR: Administrador,
}


def crear_cuenta(db, datos: CrearCuentaIn) -> Usuario:
    """RF-040: crea cuentas de inspector, mantenimiento o administrador."""
    if repository.buscar_correo(db, datos.correo) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El correo ya esta registrado",
        )
    rol = TipoRol(datos.rol)
    usuario = _CLASES_POR_ROL[rol](
        nombre=datos.nombre.strip(),
        correo=datos.correo.lower(),
        contrasena=hash_password(datos.contrasena),
        rol=rol,
        habilitado=True,
    )
    return repository.crear(db, usuario)


def cambiar_habilitacion(db, id_usuario: int, datos: HabilitacionIn) -> Usuario:
    """RF-040: deshabilitada → no puede iniciar sesion (lo valida RF-037)."""
    usuario = db.get(Usuario, id_usuario)
    if usuario is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cuenta inexistente")
    usuario.habilitado = datos.habilitado
    return repository.guardar(db, usuario)


def crear_categoria(db, datos: CategoriaIn) -> CategoriaDano:
    """RF-042: nueva categoria disponible para registrar reportes."""
    existe = (
        db.query(CategoriaDano)
        .filter(CategoriaDano.nombre.ilike(datos.nombre.strip()))
        .first()
    )
    if existe is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe una categoria con ese nombre",
        )
    return repository.crear(
        db, CategoriaDano(nombre=datos.nombre.strip(), habilitada=True)
    )


def modificar_categoria(db, id_categoria: int, datos: CategoriaPatch) -> CategoriaDano:
    """RF-042: modificar o deshabilitar; los reportes existentes la conservan."""
    categoria = repository.buscar_categoria(db, id_categoria)
    if categoria is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoria inexistente")
    if datos.nombre is not None:
        categoria.nombre = datos.nombre.strip()
    if datos.habilitada is not None:
        categoria.habilitada = datos.habilitada
    return repository.guardar(db, categoria)


# --- RF-045 · Reglas de priorizacion ---------------------------------------


def crear_regla(db, datos) -> "ReglaPriorizacion":
    """RF-045: crea la regla; los reportes nuevos se evaluan con ella."""
    import json

    from ...models import Nivel, ReglaPriorizacion, TipoRegla

    regla = ReglaPriorizacion(
        tipo=TipoRegla(datos.tipo),
        condicion=json.dumps(datos.condicion, ensure_ascii=False),
        gravedad_resultante=Nivel(datos.gravedad_resultante)
        if datos.gravedad_resultante
        else None,
        prioridad_resultante=Nivel(datos.prioridad_resultante)
        if datos.prioridad_resultante
        else None,
        activa=datos.activa,
    )
    return repository.crear(db, regla)


def modificar_regla(db, id_regla: int, datos) -> "ReglaPriorizacion":
    """RF-045: modifica condicion, resultado o activacion de la regla."""
    import json

    from ...models import Nivel, ReglaPriorizacion

    regla = repository.buscar_regla(db, id_regla)
    if regla is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Regla inexistente")
    if datos.condicion is not None:
        regla.condicion = json.dumps(datos.condicion, ensure_ascii=False)
    if datos.gravedad_resultante is not None:
        regla.gravedad_resultante = Nivel(datos.gravedad_resultante)
    if datos.prioridad_resultante is not None:
        regla.prioridad_resultante = Nivel(datos.prioridad_resultante)
    if datos.activa is not None:
        regla.activa = datos.activa
    return repository.guardar(db, regla)


# --- RF-043 · Barrios como poligonos GeoJSON -------------------------------


def _geojson_postgis_valido(db, poligono_texto: str) -> None:
    """RF-043: PostGIS valida la geometria con ST_IsValid antes de guardar.

    Si el GeoJSON no es parseable por ST_GeomFromGeoJSON se revierte la
    transaccion y se responde 400 (nunca se guarda un poligono corrupto).
    """
    from sqlalchemy import text as sql_text

    try:
        valido = db.execute(
            sql_text(
                "SELECT ST_IsValid(ST_SetSRID(ST_GeomFromGeoJSON(:g), 4326))"
            ),
            {"g": poligono_texto},
        ).scalar()
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El GeoJSON no es una geometria interpretable",
        )
    if not valido:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El poligono GeoJSON es invalido (ST_IsValid = false)",
        )


def crear_barrio(db, datos) -> "Barrio":
    """RF-043: alta de barrio con nombre unico y poligono validado."""
    import json

    from ...models import Barrio

    nombre = datos.nombre.strip()
    if repository.barrio_por_nombre(db, nombre) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un barrio con ese nombre",
        )
    poligono_texto = json.dumps(datos.poligono, ensure_ascii=False)
    _geojson_postgis_valido(db, poligono_texto)
    return repository.crear(db, Barrio(nombre=nombre, poligono=poligono_texto))


def modificar_barrio(db, id_barrio: int, datos) -> "Barrio":
    """RF-043: cambia nombre y/o poligono de un barrio existente."""
    import json

    barrio = repository.buscar_barrio(db, id_barrio)
    if barrio is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Barrio inexistente")
    if datos.nombre is not None:
        nombre = datos.nombre.strip()
        repetido = repository.barrio_por_nombre(db, nombre)
        if repetido is not None and repetido.id_barrio != id_barrio:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya existe un barrio con ese nombre",
            )
        barrio.nombre = nombre
    if datos.poligono is not None:
        poligono_texto = json.dumps(datos.poligono, ensure_ascii=False)
        _geojson_postgis_valido(db, poligono_texto)
        barrio.poligono = poligono_texto
    return repository.guardar(db, barrio)


def eliminar_barrio(db, id_barrio: int) -> None:
    """RF-043: baja del barrio (los reportes quedan sin barrio: SET NULL)."""
    barrio = repository.buscar_barrio(db, id_barrio)
    if barrio is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Barrio inexistente")
    try:
        db.delete(barrio)
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se puede eliminar el barrio (tiene dependencias)",
        )

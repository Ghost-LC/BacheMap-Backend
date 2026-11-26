"""Reglas de negocio del M2 · Registro de reportes (RF-001 a RF-010).

DA-02: categoria, descripcion, ubicacion y de 1 a 5 fotografias son
obligatorias; el riesgo es opcional (vehiculos, peatones, ambos, ninguno).
DA-05: se conservan la coordenada original (GPS) y la ajustada (manual).
"""
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import text

from ...core.config import get_settings
from ...models import (
    CategoriaDano,
    EstadoReporte,
    Fotografia,
    Reporte,
    RiesgoIndicado,
    TipoFoto,
)
from ...models.usuario import Usuario
from ..mapa import service as mapa_service
from ..seguimiento import service as seguimiento_service
from . import repository

settings = get_settings()

EXTENSIONES_PERMITIDAS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_FOTOS = 5
MAX_POR_FOTO_BYTES = 10 * 1024 * 1024  # 10 MB por imagen (control basico)


def _validar_datos(
    categoria_id: int | None,
    descripcion: str | None,
    latitud: float | None,
    longitud: float | None,
    cantidad_fotos: int,
) -> None:
    """RF-009: impide el envio sin los datos obligatorios."""
    faltantes: list[str] = []
    if not categoria_id:
        faltantes.append("categoria")
    if not descripcion or not descripcion.strip():
        faltantes.append("descripcion")
    if latitud is None or longitud is None:
        faltantes.append("ubicacion")
    if cantidad_fotos < 1:
        faltantes.append("fotografia (minimo 1)")
    if cantidad_fotos > MAX_FOTOS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximo {MAX_FOTOS} fotografias por reporte",
        )
    if faltantes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Faltan datos obligatorios: " + ", ".join(faltantes),
        )


async def _guardar_archivo(archivo: UploadFile, id_reporte: int, indice: int) -> str:
    """RF-007: guarda la imagen original sin modificar, con nombre unico."""
    contenido = await archivo.read()
    if len(contenido) > MAX_POR_FOTO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"La fotografia {indice} supera el maximo de 10 MB",
        )
    extension = Path(archivo.filename or "").suffix.lower()
    if extension not in EXTENSIONES_PERMITIDAS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Formato de imagen no permitido: {extension or '(sin extension)'}",
        )
    carpeta = Path(settings.storage_dir) / "fotos"
    carpeta.mkdir(parents=True, exist_ok=True)
    nombre = f"{uuid.uuid4().hex}_r{id_reporte}{extension}"
    (carpeta / nombre).write_bytes(contenido)
    return str(carpeta / nombre)


async def crear_reporte(
    db,
    ciudadano: Usuario,
    *,
    categoria_id: int,
    descripcion: str,
    latitud: float,
    longitud: float,
    riesgo: str = "NINGUNO",
    latitud_original: float | None = None,
    longitud_original: float | None = None,
    precision_gps: float | None = None,
    fotos: list[UploadFile] | None = None,
    id_operacion: str | None = None,
    fecha_captura: datetime | None = None,
) -> Reporte:
    """RF-001/002/003/005/006/009/010: crea el reporte completo.

    RF-010: nace en 'Reportado' y pasa automaticamente a 'Pendiente de
    revision' (RF-029) dejando su registro en el historial (RF-030).
    """
    fotos = fotos or []
    if id_operacion:
        # Serializa reintentos concurrentes de la misma operación hasta el commit.
        db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:clave, 0))"),
                   {"clave": f"reporte:{ciudadano.id_usuario}:{id_operacion}"})
        existente = db.query(Reporte).filter_by(
            id_reportante=ciudadano.id_usuario, id_operacion=id_operacion
        ).first()
        if existente is not None:
            return existente
    _validar_datos(categoria_id, descripcion, latitud, longitud, len(fotos))

    categoria = db.get(CategoriaDano, categoria_id)
    if categoria is None or not categoria.habilitada:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La categoria indicada no existe o esta deshabilitada",
        )

    try:
        riesgo_indicado = RiesgoIndicado(riesgo)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Riesgo invalido (VEHICULOS, PEATONES, AMBOS o NINGUNO)",
        )

    # RF-044: asociacion automatica al barrio que contiene la ubicacion
    # (None si el punto queda fuera de todo poligono)
    id_barrio = mapa_service.barrio_que_contiene(db, latitud, longitud)

    reporte = Reporte(
        descripcion=descripcion.strip(),
        riesgo_indicado=riesgo_indicado,
        latitud=latitud,
        longitud=longitud,
        latitud_original=latitud_original,
        longitud_original=longitud_original,
        precision_gps=precision_gps,
        estado=EstadoReporte.REPORTADO,
        id_reportante=ciudadano.id_usuario,
        id_categoria=categoria.id_categoria,
        id_barrio=id_barrio,
        id_operacion=id_operacion,
        fecha_captura=fecha_captura,
    )
    repository.crear_reporte(db, reporte)

    # RF-006 / RF-007: de 1 a 5 fotografias originales
    rutas = []
    try:
        for indice, archivo in enumerate(fotos, start=1):
            ruta = await _guardar_archivo(archivo, reporte.id_reporte, indice)
            rutas.append(ruta)
            repository.agregar_foto(
                db, Fotografia(id_reporte=reporte.id_reporte, archivo=ruta,
                               tipo=TipoFoto.ORIGINAL),
            )
        seguimiento_service.cambiar_estado(
            db, reporte, EstadoReporte.PENDIENTE_REVISION, ciudadano
        )
    except Exception:
        db.rollback()
        for ruta in rutas:
            try:
                Path(ruta).unlink(missing_ok=True)
            except OSError:
                pass
        raise
    # Un fallo de conexión durante COMMIT puede dejar un resultado ambiguo:
    # conservar archivos en ese caso evita borrar fotos de un reporte confirmado.
    db.commit()
    db.refresh(reporte)
    return reporte


def es_descartado(db, reporte: Reporte) -> bool:
    """DA-09: distingue 'descartado' de 'cerrado tras reparacion'.

    Ambos comparten el estado CERRADO_DESCARTADO; el estado anterior del
    historial indica si vino de un descarte (Pendiente de revision) o de un
    cierre verificado (Reparado).
    """
    if reporte.estado != EstadoReporte.CERRADO_DESCARTADO:
        return False
    ultimo = next(
        (h for h in reversed(reporte.historial) if h.estado_anterior is not None),
        None,
    )
    return ultimo is not None and ultimo.estado_anterior == EstadoReporte.PENDIENTE_REVISION


def puede_ver(db, reporte: Reporte, usuario: Usuario) -> bool:
    """RF-032 / DA-12: roles municipales ven todo; el ciudadano ve los suyos
    y los no descartados de otros (sin datos del reportante)."""
    from ...models import TipoRol

    if usuario.rol in (TipoRol.INSPECTOR, TipoRol.MANTENIMIENTO, TipoRol.ADMINISTRADOR):
        return True
    if reporte.id_reportante == usuario.id_usuario:
        return True
    return not es_descartado(db, reporte)

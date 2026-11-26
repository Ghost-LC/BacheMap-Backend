"""Reglas de negocio del M4 · Gestion de reparaciones (RF-020 a RF-027, RF-041).

DA-10: la asignacion es a cuadrilla O a trabajador, nunca ambos.
RF-027: solo se finaliza con descripcion del trabajo y al menos una
fotografia posterior (RF-024 + RF-025).
"""
from datetime import datetime, timezone

from fastapi import HTTPException, UploadFile, status

from ...models import (
    Cuadrilla,
    EstadoReporte,
    Fotografia,
    Material,
    Reporte,
    TipoFoto,
    TipoRol,
    Trabajo,
    Usuario,
)
from ..reportes import service as reportes_service
from ..seguimiento import service as seguimiento_service
from . import repository


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


def _exigir_estado(reporte: Reporte, esperado: EstadoReporte) -> None:
    if reporte.estado != esperado:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"El reporte debe estar en '{esperado.value}' "
                f"(actual: '{reporte.estado.value}')"
            ),
        )


def _exigir_pertenencia(trabajo: Trabajo, usuario: Usuario) -> None:
    """RF-022: el trabajo es de la persona o de su cuadrilla."""
    if trabajo.id_mantenimiento == usuario.id_usuario:
        return
    if trabajo.id_cuadrilla is not None and any(
        i.id_usuario == usuario.id_usuario for i in trabajo.cuadrilla.integrantes
    ):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="El trabajo no esta asignado a ti ni a tu cuadrilla",
    )


# ---------------------------------------------------------- RF-041 · Cuadrillas

def crear_cuadrilla(
    db, nombre: str, integrantes_ids: list[int]
) -> Cuadrilla:
    nombre = nombre.strip()
    if repository.cuadrilla_por_nombre(db, nombre) is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe una cuadrilla con ese nombre",
        )
    integrantes = repository.integrantes_de(db, integrantes_ids)
    if len(set(integrantes_ids)) != len(integrantes):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Los integrantes deben ser cuentas existentes con rol "
                "mantenimiento"
            ),
        )
    return repository.crear_cuadrilla(
        db, Cuadrilla(nombre=nombre, integrantes=integrantes)
    )


def actualizar_cuadrilla(
    db,
    cuadrilla: Cuadrilla,
    *,
    nombre: str | None = None,
    integrantes_ids: list[int] | None = None,
) -> Cuadrilla:
    if nombre is not None:
        nombre = nombre.strip()
        repetida = repository.cuadrilla_por_nombre(db, nombre)
        if repetida is not None and repetida.id_cuadrilla != cuadrilla.id_cuadrilla:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ya existe una cuadrilla con ese nombre",
            )
        cuadrilla.nombre = nombre
    if integrantes_ids is not None:
        integrantes = repository.integrantes_de(db, integrantes_ids)
        if len(set(integrantes_ids)) != len(integrantes):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Los integrantes deben ser cuentas existentes con rol "
                    "mantenimiento"
                ),
            )
        cuadrilla.integrantes = integrantes
    repository.guardar(db, cuadrilla)
    return cuadrilla


# ----------------------------------------------------- RF-020 / RF-021 · Asignar

def asignar(
    db,
    inspector: Usuario,
    *,
    id_reporte: int,
    id_cuadrilla: int | None,
    id_mantenimiento: int | None,
    fecha_programada,
) -> Trabajo:
    """RF-020: reporte aprobado vinculado a cuadrilla O trabajador (DA-10)."""
    reporte = db.get(Reporte, id_reporte)
    if reporte is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Reporte inexistente"
        )
    _exigir_estado(reporte, EstadoReporte.APROBADO_INTERVENCION)
    if repository.trabajo_de_reporte(db, id_reporte) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El reporte ya tiene una asignacion",
        )
    if (id_cuadrilla is None) == (id_mantenimiento is None):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selecciona una cuadrilla o un trabajador, pero no ambos",
        )
    if id_cuadrilla is not None:
        if repository.buscar_cuadrilla(db, id_cuadrilla) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Cuadrilla inexistente"
            )
    else:
        trabajador = db.get(Usuario, id_mantenimiento)
        if trabajador is None or trabajador.rol != TipoRol.MANTENIMIENTO:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El responsable debe ser un trabajador de mantenimiento",
            )

    trabajo = repository.crear_trabajo(
        db,
        Trabajo(
            id_reporte=id_reporte,
            id_cuadrilla=id_cuadrilla,
            id_mantenimiento=id_mantenimiento,
            fecha_programada=fecha_programada,
        ),
    )
    db.commit()
    db.refresh(trabajo)
    return trabajo


def programar_fecha(db, trabajo: Trabajo, fecha) -> Trabajo:
    """RF-021: la fecha programada queda guardada y visible al responsable."""
    trabajo.fecha_programada = fecha
    repository.guardar(db, trabajo)
    return trabajo


# --------------------------------------------------------------- RF-023 · Inicio

def iniciar(db, trabajador: Usuario, trabajo: Trabajo) -> Trabajo:
    _exigir_pertenencia(trabajo, trabajador)
    _exigir_estado(trabajo.reporte, EstadoReporte.APROBADO_INTERVENCION)
    trabajo.fecha_inicio = _ahora()
    seguimiento_service.cambiar_estado(
        db, trabajo.reporte, EstadoReporte.EN_REPARACION, trabajador
    )
    repository.guardar(db, trabajo)
    return trabajo


# ------------------------------------------- RF-024 / RF-026 · Detalle y avisos

def guardar_detalle(
    db,
    trabajador: Usuario,
    trabajo: Trabajo,
    *,
    descripcion_trabajo: str,
    observaciones: str | None,
    materiales: list,
) -> Trabajo:
    """RF-024: descripcion y materiales; RF-026: observaciones opcionales."""
    _exigir_pertenencia(trabajo, trabajador)
    _exigir_estado(trabajo.reporte, EstadoReporte.EN_REPARACION)
    trabajo.descripcion_trabajo = descripcion_trabajo.strip()
    trabajo.observaciones = (
        observaciones.strip() if observaciones and observaciones.strip() else None
    )
    trabajo.materiales.clear()
    for material in materiales:
        trabajo.materiales.append(
            Material(nombre=material.nombre.strip(), cantidad=material.cantidad)
        )
    repository.guardar(db, trabajo)
    return trabajo


# ------------------------------------------------------------- RF-025 · Fotos

async def agregar_fotos_posteriores(
    db, trabajador: Usuario, trabajo: Trabajo, fotos: list[UploadFile]
) -> list[Fotografia]:
    """RF-025: fotos posteriores diferenciadas de las originales, con las
    condiciones de RF-007 (formato, 10 MB y hasta 5)."""
    _exigir_pertenencia(trabajo, trabajador)
    _exigir_estado(trabajo.reporte, EstadoReporte.EN_REPARACION)
    if not fotos:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Adjunta al menos 1 fotografia posterior",
        )
    reporte = trabajo.reporte
    existentes = sum(1 for f in reporte.fotografias if f.tipo == TipoFoto.POSTERIOR)
    if existentes + len(fotos) > reportes_service.MAX_FOTOS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Maximo {reportes_service.MAX_FOTOS} fotografias posteriores "
                "por reporte"
            ),
        )
    creadas: list[Fotografia] = []
    for indice, archivo in enumerate(fotos, start=1):
        ruta = await reportes_service._guardar_archivo(
            archivo, reporte.id_reporte, indice
        )
        foto = Fotografia(
            id_reporte=reporte.id_reporte, archivo=ruta, tipo=TipoFoto.POSTERIOR
        )
        db.add(foto)
        creadas.append(foto)
    db.flush()
    db.commit()
    for foto in creadas:
        db.refresh(foto)
    return creadas


# ------------------------------------------------------------ RF-027 · Finalizar

def finalizar(db, trabajador: Usuario, trabajo: Trabajo) -> Trabajo:
    _exigir_pertenencia(trabajo, trabajador)
    _exigir_estado(trabajo.reporte, EstadoReporte.EN_REPARACION)
    if not trabajo.descripcion_trabajo:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Falta la descripción del trabajo realizado",
        )
    if not any(f.tipo == TipoFoto.POSTERIOR for f in trabajo.reporte.fotografias):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Falta al menos una fotografía posterior a la reparación",
        )
    trabajo.fecha_fin = _ahora()
    seguimiento_service.cambiar_estado(
        db, trabajo.reporte, EstadoReporte.REPARADO, trabajador
    )
    repository.guardar(db, trabajo)
    return trabajo

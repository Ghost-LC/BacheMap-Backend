"""M4 · Gestion de reparaciones — endpoints (RF-020 a RF-027, RF-041)."""
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.deps import require_roles
from ...models import TipoRol, Usuario
from . import repository, service
from .schemas import (
    AsignacionIn,
    CuadrillaIn,
    CuadrillaOut,
    CuadrillaPatch,
    DetalleTrabajoIn,
    DisponibleOut,
    FechaProgramadaIn,
    FotoOut,
    IntegranteOut,
    MaterialOut,
    ReporteTrabajoOut,
    TrabajoOut,
)

router = APIRouter()
solo_inspector = require_roles(TipoRol.INSPECTOR)
solo_mantenimiento = require_roles(TipoRol.MANTENIMIENTO)
solo_admin = require_roles(TipoRol.ADMINISTRADOR)
personal = require_roles(
    TipoRol.INSPECTOR, TipoRol.MANTENIMIENTO, TipoRol.ADMINISTRADOR
)


def _trabajo_o_404(db: Session, id_trabajo: int):
    trabajo = repository.buscar_trabajo(db, id_trabajo)
    if trabajo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Trabajo inexistente")
    return trabajo


def _foto_out(foto) -> FotoOut:
    return FotoOut(
        id_foto=foto.id_foto,
        fecha_registro=foto.fecha_registro,
        tipo=foto.tipo.value,
        url=f"/api/reportes/{foto.id_reporte}/fotografias/{foto.id_foto}",
    )


def _cuadrilla_out(cuadrilla) -> CuadrillaOut:
    return CuadrillaOut(
        id_cuadrilla=cuadrilla.id_cuadrilla,
        nombre=cuadrilla.nombre,
        integrantes=[
            IntegranteOut(
                id_usuario=i.id_usuario, nombre=i.nombre, correo=i.correo
            )
            for i in cuadrilla.integrantes
        ],
    )


def _reporte_out(reporte) -> ReporteTrabajoOut:
    evaluacion = reporte.evaluacion
    return ReporteTrabajoOut(
        id_reporte=reporte.id_reporte,
        categoria=reporte.categoria.nombre,
        descripcion=reporte.descripcion,
        fecha_hora=reporte.fecha_hora,
        estado=reporte.estado.value,
        latitud=reporte.latitud,
        longitud=reporte.longitud,
        prioridad=evaluacion.prioridad.value if evaluacion else None,
        urgente=evaluacion.urgente if evaluacion else None,
        fotografias=[_foto_out(f) for f in reporte.fotografias],
    )


def _trabajo_out(trabajo) -> TrabajoOut:
    return TrabajoOut(
        id_trabajo=trabajo.id_trabajo,
        id_reporte=trabajo.id_reporte,
        id_cuadrilla=trabajo.id_cuadrilla,
        cuadrilla=trabajo.cuadrilla.nombre if trabajo.cuadrilla else None,
        id_mantenimiento=trabajo.id_mantenimiento,
        responsable=trabajo.responsable.nombre if trabajo.responsable else None,
        fecha_programada=trabajo.fecha_programada,
        fecha_inicio=trabajo.fecha_inicio,
        fecha_fin=trabajo.fecha_fin,
        descripcion_trabajo=trabajo.descripcion_trabajo,
        observaciones=trabajo.observaciones,
        materiales=[
            MaterialOut(nombre=m.nombre, cantidad=m.cantidad)
            for m in trabajo.materiales
        ],
        reporte=_reporte_out(trabajo.reporte),
    )


# ------------------------------------------------------ RF-041 · Cuadrillas

@router.get("/cuadrillas", response_model=list[CuadrillaOut])
def listar_cuadrillas(
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(personal),
):
    """Listado para asignar (RF-020) y para gestionar (RF-041)."""
    return [_cuadrilla_out(c) for c in repository.listar_cuadrillas(db)]


@router.post("/cuadrillas", status_code=status.HTTP_201_CREATED, response_model=CuadrillaOut)
def crear_cuadrilla(
    datos: CuadrillaIn,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(solo_admin),
):
    """RF-041 · Crear cuadrilla con sus integrantes."""
    return _cuadrilla_out(
        service.crear_cuadrilla(db, datos.nombre, datos.integrantes)
    )


@router.patch("/cuadrillas/{id_cuadrilla}", response_model=CuadrillaOut)
def actualizar_cuadrilla(
    id_cuadrilla: int,
    datos: CuadrillaPatch,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(solo_admin),
):
    """RF-041 · Renombrar y/o reemplazar integrantes."""
    cuadrilla = repository.buscar_cuadrilla(db, id_cuadrilla)
    if cuadrilla is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cuadrilla inexistente")
    cuadrilla = service.actualizar_cuadrilla(
        db,
        cuadrilla,
        nombre=datos.nombre,
        integrantes_ids=datos.integrantes,
    )
    return _cuadrilla_out(cuadrilla)


# ----------------------------------------------------- RF-020 / RF-021 · Asignar

@router.get("/trabajadores", response_model=list[IntegranteOut])
def listar_trabajadores(
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(personal),
):
    """RF-020: cuentas de mantenimiento para elegir como responsable."""
    return [
        IntegranteOut(id_usuario=u.id_usuario, nombre=u.nombre, correo=u.correo)
        for u in repository.trabajadores(db)
    ]


@router.get("/disponibles", response_model=list[DisponibleOut])
def reportes_disponibles(
    db: Session = Depends(get_db),
    inspector: Usuario = Depends(solo_inspector),
):
    """RF-020: reportes aprobados y todavia sin asignar."""
    salida = []
    for reporte in repository.reportes_disponibles(db):
        evaluacion = reporte.evaluacion
        salida.append(
            DisponibleOut(
                id_reporte=reporte.id_reporte,
                categoria=reporte.categoria.nombre,
                descripcion=reporte.descripcion,
                fecha_hora=reporte.fecha_hora,
                latitud=reporte.latitud,
                longitud=reporte.longitud,
                prioridad=evaluacion.prioridad.value if evaluacion else None,
                cantidad_fotos=len(reporte.fotografias),
            )
        )
    return salida


@router.post("/trabajos", status_code=status.HTTP_201_CREATED, response_model=TrabajoOut)
def asignar_trabajo(
    datos: AsignacionIn,
    db: Session = Depends(get_db),
    inspector: Usuario = Depends(solo_inspector),
):
    """RF-020 (asignacion) + RF-021 (fecha programada opcional)."""
    trabajo = service.asignar(
        db,
        inspector,
        id_reporte=datos.id_reporte,
        id_cuadrilla=datos.id_cuadrilla,
        id_mantenimiento=datos.id_mantenimiento,
        fecha_programada=datos.fecha_programada,
    )
    return _trabajo_out(trabajo)


@router.patch("/trabajos/{id_trabajo}", response_model=TrabajoOut)
def programar_trabajo(
    id_trabajo: int,
    datos: FechaProgramadaIn,
    db: Session = Depends(get_db),
    inspector: Usuario = Depends(solo_inspector),
):
    """RF-021 · Registrar/ajustar la fecha programada de intervencion."""
    trabajo = _trabajo_o_404(db, id_trabajo)
    return _trabajo_out(
        service.programar_fecha(db, trabajo, datos.fecha_programada)
    )


# ------------------------------------------------------ RF-022 · Mantenimiento

@router.get("/mis-trabajos", response_model=list[TrabajoOut])
def mis_trabajos(
    db: Session = Depends(get_db),
    trabajador: Usuario = Depends(solo_mantenimiento),
):
    """RF-022: los trabajos propios y de sus cuadrillas, y ningun otro."""
    return [
        _trabajo_out(t) for t in repository.trabajos_de(db, trabajador)
    ]


@router.get("/trabajos/{id_trabajo}", response_model=TrabajoOut)
def detalle_trabajo(
    id_trabajo: int,
    db: Session = Depends(get_db),
    trabajador: Usuario = Depends(solo_mantenimiento),
):
    trabajo = _trabajo_o_404(db, id_trabajo)
    service._exigir_pertenencia(trabajo, trabajador)
    return _trabajo_out(trabajo)


# ----------------------------------------------------------- RF-023 · Inicio

@router.post("/trabajos/{id_trabajo}/iniciar", response_model=TrabajoOut)
def iniciar_trabajo(
    id_trabajo: int,
    db: Session = Depends(get_db),
    trabajador: Usuario = Depends(solo_mantenimiento),
):
    """RF-023 · Inicio de la reparacion: Aprobado -> En reparacion."""
    trabajo = _trabajo_o_404(db, id_trabajo)
    return _trabajo_out(service.iniciar(db, trabajador, trabajo))


# --------------------------------------------- RF-024 / RF-026 · Detalle y avisos

@router.put("/trabajos/{id_trabajo}/detalle", response_model=TrabajoOut)
def guardar_detalle(
    id_trabajo: int,
    datos: DetalleTrabajoIn,
    db: Session = Depends(get_db),
    trabajador: Usuario = Depends(solo_mantenimiento),
):
    """RF-024 (trabajo + materiales) y RF-026 (observaciones opcionales)."""
    trabajo = _trabajo_o_404(db, id_trabajo)
    return _trabajo_out(
        service.guardar_detalle(
            db,
            trabajador,
            trabajo,
            descripcion_trabajo=datos.descripcion_trabajo,
            observaciones=datos.observaciones,
            materiales=datos.materiales,
        )
    )


# ------------------------------------------------------------- RF-025 · Fotos

@router.post("/trabajos/{id_trabajo}/fotos", response_model=list[FotoOut])
async def fotos_posteriores(
    id_trabajo: int,
    fotos: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    trabajador: Usuario = Depends(solo_mantenimiento),
):
    """RF-025 · Fotografias posteriores, diferenciadas de las originales."""
    trabajo = _trabajo_o_404(db, id_trabajo)
    creadas = await service.agregar_fotos_posteriores(
        db, trabajador, trabajo, fotos
    )
    return [_foto_out(f) for f in creadas]


# ------------------------------------------------------------ RF-027 · Finalizar

@router.post("/trabajos/{id_trabajo}/finalizar", response_model=TrabajoOut)
def finalizar_trabajo(
    id_trabajo: int,
    db: Session = Depends(get_db),
    trabajador: Usuario = Depends(solo_mantenimiento),
):
    """RF-027 · Finalizacion: En reparacion -> Reparado (con descripcion y
    al menos una fotografia posterior)."""
    trabajo = _trabajo_o_404(db, id_trabajo)
    return _trabajo_out(service.finalizar(db, trabajador, trabajo))

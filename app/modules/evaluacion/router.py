"""M3 · Evaluacion y priorizacion — endpoints (RF-011 a RF-019)."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.deps import require_roles
from ...models import TipoRol, Usuario
from . import repository, service
from .schemas import (
    EstadoOut,
    EvaluarIn,
    EvaluacionOut,
    JustificacionIn,
    PendienteOut,
    PropuestaOut,
    ResultadoIn,
)

router = APIRouter()
solo_inspector = require_roles(TipoRol.INSPECTOR)


def _reporte_o_404(db: Session, id_reporte: int):
    reporte = repository.buscar_reporte(db, id_reporte)
    if reporte is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Reporte inexistente")
    return reporte


@router.get("/pendientes", response_model=list[PendienteOut])
def bandeja_pendientes(
    db: Session = Depends(get_db),
    inspector: Usuario = Depends(solo_inspector),
):
    """RF-011 · Reportes en 'Pendiente de revision' con su gravedad propuesta."""
    salida = []
    for reporte in repository.pendientes(db):
        propuesta = service.calcular_propuesta(db, reporte)
        salida.append(
            PendienteOut(
                id_reporte=reporte.id_reporte,
                descripcion=reporte.descripcion,
                fecha_hora=reporte.fecha_hora,
                categoria=reporte.categoria.nombre,
                riesgo_indicado=reporte.riesgo_indicado.value,
                estado=reporte.estado.value,
                latitud=reporte.latitud,
                longitud=reporte.longitud,
                precision_gps=reporte.precision_gps,
                cantidad_fotos=len(reporte.fotografias),
                gravedad_propuesta=propuesta.gravedad.value,
            )
        )
    return salida


@router.get("/{id_reporte}/propuesta", response_model=PropuestaOut)
def propuesta_reporte(
    id_reporte: int,
    db: Session = Depends(get_db),
    inspector: Usuario = Depends(solo_inspector),
):
    """RF-012/RF-014/RF-015 · Valores propuestos por el sistema."""
    reporte = _reporte_o_404(db, id_reporte)
    propuesta = service.calcular_propuesta(db, reporte)
    return PropuestaOut(
        gravedad_propuesta=propuesta.gravedad.value,
        prioridad_propuesta=propuesta.prioridad.value,
        urgente_propuesto=propuesta.urgente,
        regla_aplicada=propuesta.regla_aplicada,
    )


@router.get("/{id_reporte}/evaluacion", response_model=EvaluacionOut)
def obtener_evaluacion(
    id_reporte: int,
    db: Session = Depends(get_db),
    inspector: Usuario = Depends(solo_inspector),
):
    """Consulta de la evaluacion registrada (RF-013): permite retomar el
    formulario y habilitar las decisiones RF-017/RF-018."""
    _reporte_o_404(db, id_reporte)
    evaluacion = repository.evaluacion_de(db, id_reporte)
    if evaluacion is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "El reporte aun no tiene evaluacion"
        )
    return evaluacion


@router.post("/{id_reporte}/evaluar", response_model=EvaluacionOut)
def evaluar_reporte(
    id_reporte: int,
    datos: EvaluarIn,
    db: Session = Depends(get_db),
    inspector: Usuario = Depends(solo_inspector),
):
    """RF-013/RF-014/RF-015/RF-016 · Riesgos y confirmacion de la evaluacion."""
    reporte = _reporte_o_404(db, id_reporte)
    return service.evaluar(db, reporte, inspector, datos)


@router.post("/{id_reporte}/aprobar", response_model=EstadoOut)
def aprobar_reporte(
    id_reporte: int,
    db: Session = Depends(get_db),
    inspector: Usuario = Depends(solo_inspector),
):
    """RF-017 · Aprobado para intervencion."""
    reporte = _reporte_o_404(db, id_reporte)
    service.aprobar(db, reporte, inspector)
    db.commit()
    return EstadoOut(
        mensaje="Reporte aprobado para intervencion",
        id_reporte=reporte.id_reporte,
        estado=reporte.estado.value,
    )


@router.post("/{id_reporte}/descartar", response_model=EstadoOut)
def descartar_reporte(
    id_reporte: int,
    datos: JustificacionIn,
    db: Session = Depends(get_db),
    inspector: Usuario = Depends(solo_inspector),
):
    """RF-018 · Descarte con justificacion obligatoria."""
    reporte = _reporte_o_404(db, id_reporte)
    service.descartar(db, reporte, inspector, datos.justificacion)
    db.commit()
    return EstadoOut(
        mensaje="Reporte descartado",
        id_reporte=reporte.id_reporte,
        estado=reporte.estado.value,
    )


@router.post("/{id_reporte}/cerrar", response_model=EstadoOut)
def cerrar_reporte(
    id_reporte: int,
    datos: ResultadoIn,
    db: Session = Depends(get_db),
    inspector: Usuario = Depends(solo_inspector),
):
    """RF-019 · Cierre tras verificar la reparacion."""
    reporte = _reporte_o_404(db, id_reporte)
    service.cerrar(db, reporte, inspector, datos.resultado)
    db.commit()
    return EstadoOut(
        mensaje="Reporte cerrado",
        id_reporte=reporte.id_reporte,
        estado=reporte.estado.value,
    )

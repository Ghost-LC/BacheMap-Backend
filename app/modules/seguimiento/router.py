"""M5 · Seguimiento de estado — endpoints (RF-031, RF-046).

RF-028/029/030 se implementan en `service.py` (los invoca cada modulo);
RF-031 (consulta del ciudadano) y RF-046 (correccion administrativa)
viven aqui.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.deps import get_current_user, require_roles
from ...models import EstadoReporte, Reporte, TipoRol, Usuario
from . import repository, service
from .schemas import CambioEstadoOut, CorreccionIn

router = APIRouter()

solo_admin = require_roles(TipoRol.ADMINISTRADOR)

_MUNICIPAL = (TipoRol.INSPECTOR, TipoRol.MANTENIMIENTO, TipoRol.ADMINISTRADOR)


def _a_out(registro) -> CambioEstadoOut:
    return CambioEstadoOut(
        estado_anterior=registro.estado_anterior.value
        if registro.estado_anterior
        else None,
        estado_nuevo=registro.estado_nuevo.value,
        fecha_hora=registro.fecha_hora,
        usuario=registro.usuario.nombre if registro.usuario else "Desconocido",
        justificacion=registro.justificacion,
    )


@router.get("/historial/{id_reporte}", response_model=list[CambioEstadoOut])
def historial_reporte(
    id_reporte: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_current_user),
):
    """RF-031 · Historial completo de cambios (fecha, hora, usuario).

    El ciudadano solo consulta sus propios reportes (403 en caso contrario);
    los roles municipales pueden consultar cualquiera.
    """
    reporte = db.get(Reporte, id_reporte)
    if reporte is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Reporte inexistente"
        )
    if usuario.rol == TipoRol.CIUDADANO and reporte.id_reportante != usuario.id_usuario:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo puedes consultar el historial de tus propios reportes",
        )
    return [_a_out(r) for r in repository.historial_de(db, id_reporte)]


@router.post("/correccion", response_model=CambioEstadoOut, status_code=status.HTTP_200_OK)
def corregir_estado(
    datos: CorreccionIn,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(solo_admin),
):
    """RF-046 · Correccion de estado por el administrador.

    Exige justificacion obligatoria (422 sin ella) y rechaza el mismo
    estado vigente (409). Es la unica via que salta el control RF-029.
    """
    reporte = db.get(Reporte, datos.id_reporte)
    if reporte is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Reporte inexistente"
        )
    nuevo = EstadoReporte(datos.estado)
    if reporte.estado == nuevo:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El reporte ya se encuentra en ese estado",
        )
    service.cambiar_estado(
        db, reporte, nuevo, admin, justificacion=datos.justificacion
    )
    db.commit()
    db.refresh(reporte)
    ultimo = repository.historial_de(db, reporte.id_reporte)[-1]
    return _a_out(ultimo)

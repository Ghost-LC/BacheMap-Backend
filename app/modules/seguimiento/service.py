"""Maquina de estados del reporte (RF-028, RF-029, RF-030).

Unico lugar donde viven las transiciones (decision de arquitectura del stack):
los demas modulos llaman a `cambiar_estado` en lugar de escribir el estado
directamente.
"""
from fastapi import HTTPException, status

from ...models import EstadoReporte, Reporte, TipoRol, Usuario
from . import repository

# (estado actual, estado siguiente) -> roles autorizados (RF-029)
TRANSICIONES: dict[tuple[EstadoReporte, EstadoReporte], set[TipoRol]] = {
    (EstadoReporte.REPORTADO, EstadoReporte.PENDIENTE_REVISION): {
        TipoRol.CIUDADANO
    },  # automatica al aceptar el envio
    (EstadoReporte.PENDIENTE_REVISION, EstadoReporte.APROBADO_INTERVENCION): {
        TipoRol.INSPECTOR
    },
    (EstadoReporte.PENDIENTE_REVISION, EstadoReporte.CERRADO_DESCARTADO): {
        TipoRol.INSPECTOR
    },
    (EstadoReporte.APROBADO_INTERVENCION, EstadoReporte.EN_REPARACION): {
        TipoRol.MANTENIMIENTO
    },
    (EstadoReporte.EN_REPARACION, EstadoReporte.REPARADO): {
        TipoRol.MANTENIMIENTO
    },
    (EstadoReporte.REPARADO, EstadoReporte.CERRADO_DESCARTADO): {
        TipoRol.INSPECTOR
    },
}


def puede_transitar(desde: EstadoReporte, hasta: EstadoReporte, rol: TipoRol) -> bool:
    permitidos = TRANSICIONES.get((desde, hasta))
    return permitidos is not None and rol in permitidos


def cambiar_estado(
    db,
    reporte: Reporte,
    nuevo: EstadoReporte,
    usuario: Usuario,
    justificacion: str | None = None,
) -> Reporte:
    """Ejecuta la transicion validando rol (RF-029) y registrando el cambio
    (RF-030).

    RF-046: el administrador puede corregir a cualquier estado si adjunta
    justificacion; en ese caso se salta la tabla de transiciones (es la
    unica excepcion a RF-029).
    """
    desde = reporte.estado
    es_correccion = usuario.rol == TipoRol.ADMINISTRADOR and bool(justificacion)

    if not es_correccion:
        if (desde, nuevo) not in TRANSICIONES:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Transicion no permitida: {desde.value} -> {nuevo.value}",
            )
        if not puede_transitar(desde, nuevo, usuario.rol):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"El rol {usuario.rol.value} no puede ejecutar esa transicion",
            )

    repository.registrar_cambio(
        db,
        reporte,
        estado_anterior=desde,
        estado_nuevo=nuevo,
        id_usuario=usuario.id_usuario,
        justificacion=justificacion,
    )
    reporte.estado = nuevo
    # RF-031: la justificacion visible en el reporte pertenece al
    # cierre/descarte; al salir de ese estado se limpia
    if nuevo == EstadoReporte.CERRADO_DESCARTADO and justificacion:
        reporte.justificacion = justificacion
    elif desde == EstadoReporte.CERRADO_DESCARTADO:
        reporte.justificacion = None
    return reporte

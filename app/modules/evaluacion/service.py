"""Reglas de negocio del M3 · Evaluacion y priorizacion (RF-011 a RF-016).

DA-06: el sistema propone la gravedad con las reglas del municipio; sin regla
aplicable la propuesta es MEDIA y la prioridad es igual a la gravedad.
DA-07: un dano es urgente cuando su gravedad es alta y hay riesgo para
peatones o ciclistas.
"""
import json
from dataclasses import dataclass

from fastapi import HTTPException, status

from ...models import (
    EstadoReporte,
    Evaluacion,
    Nivel,
    Reporte,
    TipoRegla,
    Usuario,
)
from ..seguimiento import service as seguimiento_service
from . import repository

# Clave de regla de gravedad sin coincidencia posible = todas (regla por defecto)


@dataclass
class Propuesta:
    gravedad: Nivel
    prioridad: Nivel
    urgente: bool
    regla_aplicada: str | None


def _coincide_gravedad(condicion: dict, reporte: Reporte) -> bool:
    if "categoria" in condicion:
        if str(condicion["categoria"]).lower() != reporte.categoria.nombre.lower():
            return False
    if "categoria_id" in condicion:
        if int(condicion["categoria_id"]) != reporte.id_categoria:
            return False
    if "riesgo" in condicion:
        if str(condicion["riesgo"]) != reporte.riesgo_indicado.value:
            return False
    return True


def gravedad_propuesta(db, reporte: Reporte) -> tuple[Nivel, str | None]:
    """RF-012: primera regla de gravedad que coincide; si no, MEDIA (DA-06)."""
    for regla in repository.reglas_activas(db, TipoRegla.GRAVEDAD):
        try:
            condicion = json.loads(regla.condicion)
        except json.JSONDecodeError:
            continue
        if _coincide_gravedad(condicion, reporte):
            return (
                regla.gravedad_resultante or Nivel.MEDIA,
                f"regla #{regla.id_regla}",
            )
    return Nivel.MEDIA, None


def prioridad_derivada(
    db, gravedad: Nivel, riesgos: dict[str, bool]
) -> tuple[Nivel, str | None]:
    """RF-014: primera regla de prioridad compatible; si no, igual a gravedad."""
    for regla in repository.reglas_activas(db, TipoRegla.PRIORIDAD):
        try:
            condicion = json.loads(regla.condicion)
        except json.JSONDecodeError:
            continue
        if "gravedad" in condicion and str(condicion["gravedad"]) != gravedad.value:
            continue
        requeridos = [str(r).upper() for r in condicion.get("riesgos", [])]
        nombres = {
            "PEATONES": "riesgo_peatones",
            "CICLISTAS": "riesgo_ciclistas",
            "VEHICULOS": "riesgo_vehiculos",
        }
        if requeridos and not all(
            riesgos.get(nombres.get(r, ""), False) for r in requeridos
        ):
            continue
        alguno = [str(r).upper() for r in condicion.get("algun_riesgo", [])]
        if alguno and not any(
            riesgos.get(nombres.get(r, ""), False) for r in alguno
        ):
            continue
        return (
            regla.prioridad_resultante or gravedad,
            f"regla #{regla.id_regla}",
        )
    return gravedad, None  # DA-06: sin regla, prioridad = gravedad


def es_urgente(gravedad: Nivel, riesgos: dict[str, bool]) -> bool:
    """DA-07 / RF-015: gravedad ALTA y riesgo para peatones o ciclistas."""
    return gravedad == Nivel.ALTA and (
        riesgos.get("riesgo_peatones", False) or riesgos.get("riesgo_ciclistas", False)
    )


def calcular_propuesta(db, reporte: Reporte) -> Propuesta:
    gravedad, regla_g = gravedad_propuesta(db, reporte)
    # Antes de la evaluacion del inspector no hay riesgos registrados:
    # la prioridad se deriva con riesgos en falso (los agrega RF-013).
    riesgos = {
        "riesgo_peatones": False,
        "riesgo_ciclistas": False,
        "riesgo_vehiculos": False,
    }
    prioridad, _ = prioridad_derivada(db, gravedad, riesgos)
    return Propuesta(
        gravedad=gravedad,
        prioridad=prioridad,
        urgente=es_urgente(gravedad, riesgos),
        regla_aplicada=regla_g,
    )


def _exigir_estado(reporte: Reporte, esperado: EstadoReporte) -> None:
    if reporte.estado != esperado:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"El reporte debe estar en '{esperado.value}' "
                f"(actual: '{reporte.estado.value}')"
            ),
        )


def evaluar(db, reporte: Reporte, usuario: Usuario, datos) -> Evaluacion:
    """RF-013/014/015/016: registra riesgos y confirma o modifica gravedad y prioridad."""
    _exigir_estado(reporte, EstadoReporte.PENDIENTE_REVISION)

    riesgos = {
        "riesgo_peatones": datos.riesgo_peatones,
        "riesgo_ciclistas": datos.riesgo_ciclistas,
        "riesgo_vehiculos": datos.riesgo_vehiculos,
    }

    if datos.gravedad is not None:
        gravedad = Nivel(datos.gravedad)
    else:
        gravedad, _ = gravedad_propuesta(db, reporte)

    if datos.prioridad is not None:
        prioridad = Nivel(datos.prioridad)
    else:
        # RF-016: si cambia la gravedad, la prioridad se recalcula (RF-014)
        prioridad, _ = prioridad_derivada(db, gravedad, riesgos)

    evaluacion = repository.evaluacion_de(db, reporte.id_reporte)
    if evaluacion is None:
        evaluacion = Evaluacion(
            id_reporte=reporte.id_reporte,
            id_inspector=usuario.id_usuario,
            gravedad=gravedad,
            prioridad=prioridad,
            urgente=es_urgente(gravedad, riesgos),
            fecha_evaluacion=None,  # se fija abajo con el default
        )
    evaluacion.gravedad = gravedad
    evaluacion.prioridad = prioridad
    evaluacion.urgente = es_urgente(gravedad, riesgos)
    evaluacion.riesgo_peatones = datos.riesgo_peatones
    evaluacion.riesgo_ciclistas = datos.riesgo_ciclistas
    evaluacion.riesgo_vehiculos = datos.riesgo_vehiculos
    evaluacion.id_inspector = usuario.id_usuario
    return repository.crear_o_actualizar(db, evaluacion)


def aprobar(db, reporte: Reporte, usuario: Usuario) -> Reporte:
    """RF-017: Pendiente de revision -> Aprobado para intervencion."""
    _exigir_estado(reporte, EstadoReporte.PENDIENTE_REVISION)
    seguimiento_service.cambiar_estado(
        db, reporte, EstadoReporte.APROBADO_INTERVENCION, usuario
    )
    db.commit()
    db.refresh(reporte)
    return reporte


def descartar(db, reporte: Reporte, usuario: Usuario, justificacion: str) -> Reporte:
    """RF-018: descarte con justificacion obligatoria."""
    _exigir_estado(reporte, EstadoReporte.PENDIENTE_REVISION)
    seguimiento_service.cambiar_estado(
        db,
        reporte,
        EstadoReporte.CERRADO_DESCARTADO,
        usuario,
        justificacion=justificacion,
    )
    db.commit()
    db.refresh(reporte)
    return reporte


def cerrar(db, reporte: Reporte, usuario: Usuario, resultado: str) -> Reporte:
    """RF-019: cierre de un reporte reparado con el resultado de verificacion."""
    _exigir_estado(reporte, EstadoReporte.REPARADO)
    seguimiento_service.cambiar_estado(
        db,
        reporte,
        EstadoReporte.CERRADO_DESCARTADO,
        usuario,
        justificacion=resultado,
    )
    db.commit()
    db.refresh(reporte)
    return reporte

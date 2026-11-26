"""Enumeraciones del diagrama de clases y tipos de columna asociados."""
import enum

import sqlalchemy as sa


class EstadoReporte(str, enum.Enum):
    REPORTADO = "REPORTADO"
    PENDIENTE_REVISION = "PENDIENTE_REVISION"
    APROBADO_INTERVENCION = "APROBADO_INTERVENCION"
    EN_REPARACION = "EN_REPARACION"
    REPARADO = "REPARADO"
    CERRADO_DESCARTADO = "CERRADO_DESCARTADO"


class Nivel(str, enum.Enum):
    BAJA = "BAJA"
    MEDIA = "MEDIA"
    ALTA = "ALTA"


class TipoFoto(str, enum.Enum):
    ORIGINAL = "ORIGINAL"
    POSTERIOR = "POSTERIOR"


class RiesgoIndicado(str, enum.Enum):
    VEHICULOS = "VEHICULOS"
    PEATONES = "PEATONES"
    AMBOS = "AMBOS"
    NINGUNO = "NINGUNO"


class TipoRol(str, enum.Enum):
    CIUDADANO = "ciudadano"
    INSPECTOR = "inspector"
    MANTENIMIENTO = "mantenimiento"
    ADMINISTRADOR = "administrador"


class TipoRegla(str, enum.Enum):
    """Detalle de implementacion: la regla deriva gravedad o prioridad (RF-045)."""

    GRAVEDAD = "GRAVEDAD"
    PRIORIDAD = "PRIORIDAD"


def _enum(name: str, py_enum: type[enum.Enum]) -> sa.Enum:
    """Enum nativo de PostgreSQL que almacena el valor, no el nombre del miembro."""
    return sa.Enum(
        py_enum,
        name=name,
        native_enum=True,
        values_callable=lambda e: [m.value for m in e],
    )


EstadoReporteType = _enum("estado_reporte", EstadoReporte)
NivelType = _enum("nivel", Nivel)
TipoFotoType = _enum("tipo_foto", TipoFoto)
RiesgoIndicadoType = _enum("riesgo_indicado", RiesgoIndicado)
TipoRolType = _enum("tipo_rol", TipoRol)
TipoReglaType = _enum("tipo_regla", TipoRegla)

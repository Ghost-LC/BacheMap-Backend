"""Esquemas del M7 · Administracion (RF-040, RF-042, RF-045)."""
import json
from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field, model_validator


class CrearCuentaIn(BaseModel):
    """RF-040: el administrador crea cuentas de personal (no de ciudadano)."""

    nombre: str = Field(min_length=2, max_length=120)
    correo: EmailStr
    contrasena: str = Field(min_length=6, max_length=128)
    rol: Literal["inspector", "mantenimiento", "administrador"]


class HabilitacionIn(BaseModel):
    """RF-040: habilitar o deshabilitar una cuenta."""

    habilitado: bool


class CuentaOut(BaseModel):
    id_usuario: int
    nombre: str
    correo: str
    rol: str
    habilitado: bool

    model_config = {"from_attributes": True}


class CategoriaIn(BaseModel):
    """RF-042: creacion de categorias de dano."""

    nombre: str = Field(min_length=2, max_length=120)


class CategoriaPatch(BaseModel):
    """RF-042: modificacion / deshabilitacion de una categoria."""

    nombre: str | None = Field(default=None, min_length=2, max_length=120)
    habilitada: bool | None = None


class CategoriaOut(BaseModel):
    id_categoria: int
    nombre: str
    habilitada: bool

    model_config = {"from_attributes": True}


# --- RF-045 · Reglas de priorizacion --------------------------------------

_NIVELES = {"BAJA", "MEDIA", "ALTA"}
_RIESGOS = {"PEATONES", "CICLISTAS", "VEHICULOS"}
_CLAVES_GRAVEDAD = {"categoria", "categoria_id", "riesgo"}
_CLAVES_PRIORIDAD = {"gravedad", "riesgos", "algun_riesgo"}


class ReglaIn(BaseModel):
    """RF-045: la regla asocia una condicion a una gravedad o a una prioridad."""

    tipo: Literal["GRAVEDAD", "PRIORIDAD"]
    condicion: dict[str, Any]
    gravedad_resultante: Literal["BAJA", "MEDIA", "ALTA"] | None = None
    prioridad_resultante: Literal["BAJA", "MEDIA", "ALTA"] | None = None
    activa: bool = True

    @model_validator(mode="after")
    def _validar(self) -> "ReglaIn":
        if self.tipo == "GRAVEDAD" and not self.gravedad_resultante:
            raise ValueError("La regla de GRAVEDAD exige gravedad_resultante")
        if self.tipo == "PRIORIDAD" and not self.prioridad_resultante:
            raise ValueError("La regla de PRIORIDAD exige prioridad_resultante")

        claves = set(self.condicion)
        permitidas = _CLAVES_GRAVEDAD if self.tipo == "GRAVEDAD" else _CLAVES_PRIORIDAD
        desconocidas = claves - permitidas
        if desconocidas:
            raise ValueError(
                f"Claves no permitidas en la condicion: {sorted(desconocidas)}; "
                f"permitidas: {sorted(permitidas)}"
            )
        if "riesgo" in self.condicion:
            if str(self.condicion["riesgo"]) not in _RIESGOS | {"NINGUNO"}:
                raise ValueError("riesgo debe ser VEHICULOS, PEATONES, AMBOS o NINGUNO")
        if "gravedad" in self.condicion:
            if str(self.condicion["gravedad"]) not in _NIVELES:
                raise ValueError("gravedad de la condicion debe ser BAJA, MEDIA o ALTA")
        for clave in ("riesgos", "algun_riesgo"):
            if clave in self.condicion:
                valores = self.condicion[clave]
                if not isinstance(valores, list) or not set(map(str, valores)) <= _RIESGOS:
                    raise ValueError(f"{clave} debe ser una lista de {_RIESGOS}")
        return self


class ReglaPatch(BaseModel):
    """Modificacion de una regla existente (RF-045)."""

    condicion: dict[str, Any] | None = None
    gravedad_resultante: Literal["BAJA", "MEDIA", "ALTA"] | None = None
    prioridad_resultante: Literal["BAJA", "MEDIA", "ALTA"] | None = None
    activa: bool | None = None


class ReglaOut(BaseModel):
    id_regla: int
    tipo: str
    condicion: dict[str, Any]
    gravedad_resultante: str | None
    prioridad_resultante: str | None
    activa: bool

    @classmethod
    def desde_modelo(cls, regla) -> "ReglaOut":
        return cls(
            id_regla=regla.id_regla,
            tipo=regla.tipo.value,
            condicion=json.loads(regla.condicion),
            gravedad_resultante=regla.gravedad_resultante.value
            if regla.gravedad_resultante
            else None,
            prioridad_resultante=regla.prioridad_resultante.value
            if regla.prioridad_resultante
            else None,
            activa=regla.activa,
        )


# --- RF-043 · Barrios como poligonos GeoJSON -------------------------------


def _validar_tipo_geojson(poligono: dict[str, Any]) -> dict[str, Any]:
    """RF-043: solo Polygon o MultiPolygon con coordinates presentes."""
    if poligono.get("type") not in ("Polygon", "MultiPolygon"):
        raise ValueError(
            "El poligono debe ser GeoJSON con type Polygon o MultiPolygon"
        )
    if not poligono.get("coordinates"):
        raise ValueError("El poligono no tiene coordinates")
    return poligono


class BarrioIn(BaseModel):
    """RF-043: creacion de un barrio con su poligono GeoJSON."""

    nombre: str = Field(min_length=2, max_length=120)
    poligono: dict[str, Any]

    @model_validator(mode="after")
    def _validar(self) -> "BarrioIn":
        _validar_tipo_geojson(self.poligono)
        return self


class BarrioPatch(BaseModel):
    """RF-043: modificacion de nombre y/o poligono de un barrio."""

    nombre: str | None = Field(default=None, min_length=2, max_length=120)
    poligono: dict[str, Any] | None = None

    @model_validator(mode="after")
    def _validar(self) -> "BarrioPatch":
        if self.poligono is not None:
            _validar_tipo_geojson(self.poligono)
        return self


class BarrioOut(BaseModel):
    id_barrio: int
    nombre: str
    poligono: dict[str, Any]

    @classmethod
    def desde_modelo(cls, barrio) -> "BarrioOut":
        return cls(
            id_barrio=barrio.id_barrio,
            nombre=barrio.nombre,
            poligono=json.loads(barrio.poligono),
        )

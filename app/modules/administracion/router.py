"""M7 · Administracion — endpoints (RF-040, RF-042)."""
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.deps import get_current_user, require_roles
from ...models.usuario import TipoRol, Usuario
from . import repository, service
from .schemas import (
    BarrioIn,
    BarrioOut,
    BarrioPatch,
    CategoriaIn,
    CategoriaOut,
    CategoriaPatch,
    CuentaOut,
    CrearCuentaIn,
    HabilitacionIn,
    ReglaIn,
    ReglaOut,
    ReglaPatch,
)

router = APIRouter()

solo_admin = require_roles(TipoRol.ADMINISTRADOR)


# --- RF-040 · Gestion de cuentas y roles ---------------------------------

@router.get("/cuentas", response_model=list[CuentaOut])
def listar_cuentas(
    db: Session = Depends(get_db),
    _: Usuario = Depends(solo_admin),
):
    """RF-040 · Listado de cuentas del personal."""
    return repository.listar_personal(db)


@router.post("/cuentas", status_code=status.HTTP_201_CREATED, response_model=CuentaOut)
def crear_cuenta(
    datos: CrearCuentaIn,
    db: Session = Depends(get_db),
    _: Usuario = Depends(solo_admin),
):
    """RF-040 · Crear cuenta de inspector, mantenimiento o administrador."""
    return service.crear_cuenta(db, datos)


@router.patch("/cuentas/{id_usuario}/habilitacion", response_model=CuentaOut)
def cambiar_habilitacion(
    id_usuario: int,
    datos: HabilitacionIn,
    db: Session = Depends(get_db),
    _: Usuario = Depends(solo_admin),
):
    """RF-040 · Habilitar o deshabilitar una cuenta."""
    return service.cambiar_habilitacion(db, id_usuario, datos)


# --- RF-042 · Gestion de categorias de dano ------------------------------

@router.get("/categorias", response_model=list[CategoriaOut])
def listar_categorias(
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    """RF-042/RF-001 · Catalogo vigente (lo consume el formulario de reporte)."""
    return repository.categorias(db)


@router.post("/categorias", status_code=status.HTTP_201_CREATED, response_model=CategoriaOut)
def crear_categoria(
    datos: CategoriaIn,
    db: Session = Depends(get_db),
    _: Usuario = Depends(solo_admin),
):
    """RF-042 · Crear categoria."""
    return service.crear_categoria(db, datos)


@router.patch("/categorias/{id_categoria}", response_model=CategoriaOut)
def modificar_categoria(
    id_categoria: int,
    datos: CategoriaPatch,
    db: Session = Depends(get_db),
    _: Usuario = Depends(solo_admin),
):
    """RF-042 · Modificar o deshabilitar categoria."""
    return service.modificar_categoria(db, id_categoria, datos)


# --- RF-045 · Configuracion de las reglas de priorizacion -----------------

@router.get("/reglas", response_model=list[ReglaOut])
def listar_reglas(
    db: Session = Depends(get_db),
    _: Usuario = Depends(solo_admin),
):
    """RF-045 · Reglas vigentes de gravedad y prioridad."""
    return [ReglaOut.desde_modelo(r) for r in repository.reglas(db)]


@router.post("/reglas", status_code=status.HTTP_201_CREATED, response_model=ReglaOut)
def crear_regla(
    datos: ReglaIn,
    db: Session = Depends(get_db),
    _: Usuario = Depends(solo_admin),
):
    """RF-045 · Nueva regla (los reportes nuevos se evaluan con ella)."""
    regla = service.crear_regla(db, datos)
    return ReglaOut.desde_modelo(regla)


@router.patch("/reglas/{id_regla}", response_model=ReglaOut)
def modificar_regla(
    id_regla: int,
    datos: ReglaPatch,
    db: Session = Depends(get_db),
    _: Usuario = Depends(solo_admin),
):
    """RF-045 · Modificar o desactivar una regla."""
    regla = service.modificar_regla(db, id_regla, datos)
    return ReglaOut.desde_modelo(regla)


# --- RF-043 · Barrios como poligonos GeoJSON -------------------------------

@router.get("/barrios", response_model=list[BarrioOut])
def listar_barrios(
    db: Session = Depends(get_db),
    _: Usuario = Depends(get_current_user),
):
    """RF-043 · Listado de barrios (cualquier rol autenticado lo consulta)."""
    return [BarrioOut.desde_modelo(b) for b in repository.barrios(db)]


@router.post("/barrios", status_code=status.HTTP_201_CREATED, response_model=BarrioOut)
def crear_barrio(
    datos: BarrioIn,
    db: Session = Depends(get_db),
    _: Usuario = Depends(solo_admin),
):
    """RF-043 · Crear barrio (solo administrador; GeoJSON validado)."""
    return BarrioOut.desde_modelo(service.crear_barrio(db, datos))


@router.patch("/barrios/{id_barrio}", response_model=BarrioOut)
def modificar_barrio(
    id_barrio: int,
    datos: BarrioPatch,
    db: Session = Depends(get_db),
    _: Usuario = Depends(solo_admin),
):
    """RF-043 · Modificar nombre y/o poligono de un barrio."""
    return BarrioOut.desde_modelo(service.modificar_barrio(db, id_barrio, datos))


@router.delete("/barrios/{id_barrio}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_barrio(
    id_barrio: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(solo_admin),
):
    """RF-043 · Dar de baja un barrio (los reportes quedan sin barrio)."""
    service.eliminar_barrio(db, id_barrio)
    return None

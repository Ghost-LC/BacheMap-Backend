"""M1 · Acceso y roles — endpoints (RF-036 a RF-039)."""
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from ...core.config import get_settings
from ...core.database import get_db
from ...core.deps import get_current_user
from ...models.usuario import Usuario
from . import service
from .schemas import (
    LoginIn,
    RecuperarIn,
    RegistroCiudadano,
    RestablecerIn,
    TokenOut,
    UsuarioOut,
)

router = APIRouter()
settings = get_settings()


@router.post("/registro", status_code=status.HTTP_201_CREATED, response_model=UsuarioOut)
def registro_ciudadano(datos: RegistroCiudadano, db: Session = Depends(get_db)):
    """RF-036 · Registro de cuenta de ciudadano."""
    return service.registrar_ciudadano(db, datos)


@router.post("/login", response_model=TokenOut)
def login(datos: LoginIn, db: Session = Depends(get_db)):
    """RF-037 · Autenticacion de usuarios (los cuatro roles)."""
    usuario, token = service.autenticar(db, datos)
    return TokenOut(
        access_token=token,
        id_usuario=usuario.id_usuario,
        nombre=usuario.nombre,
        rol=usuario.rol.value,
    )


@router.post("/recuperar")
def recuperar(datos: RecuperarIn, db: Session = Depends(get_db)):
    """RF-038 · Envio del enlace de recuperacion al correo registrado."""
    enlace = service.solicitar_recuperacion(db, datos.correo)
    respuesta = {"mensaje": "Si el correo esta registrado, se envio el enlace."}
    if settings.debug:
        respuesta["enlace_dev"] = enlace  # ayuda en desarrollo (sin SMTP)
    return respuesta


@router.post("/restablecer")
def restablecer(datos: RestablecerIn, db: Session = Depends(get_db)):
    """RF-038 · Nueva contrasena a partir del enlace."""
    service.restablecer_contrasena(db, datos)
    return {"mensaje": "Contrasena actualizada. Ya puedes iniciar sesion."}


@router.get("/yo", response_model=UsuarioOut)
def usuario_actual(usuario: Usuario = Depends(get_current_user)):
    """Sesion vigente (utilizada por la app para mostrar el menu del rol)."""
    return usuario

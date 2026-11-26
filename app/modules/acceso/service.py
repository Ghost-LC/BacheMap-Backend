"""Reglas de negocio del M1 · Acceso y roles (RF-036 a RF-039)."""
from fastapi import HTTPException, status

from ...core.config import get_settings
from ...core.security import (
    create_access_token,
    decode_token,
    hash_password,
    verify_password,
)
from ...models.usuario import Ciudadano, Usuario
from . import repository
from .schemas import LoginIn, RegistroCiudadano, RestablecerIn

settings = get_settings()


def registrar_ciudadano(db, datos: RegistroCiudadano) -> Usuario:
    """RF-036: crea cuenta de ciudadano; correo repetido o datos incompletos → rechazo."""
    if repository.buscar_por_correo(db, datos.correo) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El correo ya esta registrado",
        )
    usuario = Ciudadano(
        nombre=datos.nombre.strip(),
        correo=datos.correo.lower(),
        contrasena=hash_password(datos.contrasena),
    )
    return repository.crear(db, usuario)


def autenticar(db, datos: LoginIn) -> tuple[Usuario, str]:
    """RF-037: credenciales validas → token con el rol; invalidas o deshabilitada → denegado."""
    usuario = repository.buscar_por_correo(db, datos.correo)
    if usuario is None or not verify_password(datos.contrasena, usuario.contrasena):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales invalidas",
        )
    if not usuario.habilitado:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cuenta deshabilitada",
        )
    token = create_access_token(usuario.id_usuario, usuario.rol.value)
    return usuario, token


def solicitar_recuperacion(db, correo: str) -> str:
    """RF-038: genera el enlace de recuperacion.

    En desarrollo el enlace se devuelve en la respuesta y se imprime en la
    consola del servidor (SMTP real configurable en una etapa posterior).
    """
    usuario = repository.buscar_por_correo(db, correo)
    if usuario is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No existe una cuenta con ese correo",
        )
    token = create_access_token(usuario.id_usuario, usuario.rol.value, tipo="recuperacion")
    enlace = f"http://localhost:8000/api/acceso/restablecer?token={token}"
    print(f"[RECUPERACION] {usuario.correo} -> {enlace}")
    return enlace


def restablecer_contrasena(db, datos: RestablecerIn) -> None:
    """RF-038: el token de recuperacion permite fijar la contrasena nueva."""
    try:
        payload = decode_token(datos.token)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Enlace invalido o expirado",
        )
    if payload.get("tipo") != "recuperacion":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Enlace invalido para esta operacion",
        )
    usuario = repository.buscar_por_id(db, int(payload["sub"]))
    if usuario is None or not usuario.habilitado:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cuenta inexistente o deshabilitada",
        )
    usuario.contrasena = hash_password(datos.nueva_contrasena)
    repository.guardar(db, usuario)

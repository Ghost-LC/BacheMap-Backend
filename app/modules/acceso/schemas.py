"""Esquemas de entrada y salida del M1 · Acceso y roles."""
from pydantic import BaseModel, EmailStr, Field


class RegistroCiudadano(BaseModel):
    """RF-036: registro de cuenta de ciudadano (nombre, correo, contrasena)."""

    nombre: str = Field(min_length=2, max_length=120)
    correo: EmailStr
    contrasena: str = Field(min_length=6, max_length=128)


class LoginIn(BaseModel):
    """RF-037: autenticacion con correo y contrasena."""

    correo: EmailStr
    contrasena: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    id_usuario: int
    nombre: str
    rol: str


class RecuperarIn(BaseModel):
    """RF-038: solicitud de enlace de recuperacion."""

    correo: EmailStr


class RestablecerIn(BaseModel):
    """RF-038: uso del enlace para fijar una contrasena nueva."""

    token: str
    nueva_contrasena: str = Field(min_length=6, max_length=128)


class UsuarioOut(BaseModel):
    id_usuario: int
    nombre: str
    correo: str
    rol: str
    habilitado: bool

    model_config = {"from_attributes": True}

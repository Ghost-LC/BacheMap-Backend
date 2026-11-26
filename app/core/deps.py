"""Dependencias de autenticacion y control de acceso por rol (RF-039)."""
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from ..models.usuario import TipoRol, Usuario
from .database import get_db
from .security import decode_token

_bearer = HTTPBearer(auto_error=False)

_CREDENCIALES_INVALIDAS = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Credenciales invalidas o sesion expirada",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> Usuario:
    """Extrae el usuario del token JWT. Requiere cuenta habilitada."""
    if credentials is None:
        raise _CREDENCIALES_INVALIDAS
    try:
        payload = decode_token(credentials.credentials)
    except Exception:
        raise _CREDENCIALES_INVALIDAS
    user = db.get(Usuario, int(payload["sub"]))
    if user is None or not user.habilitado:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cuenta inexistente o deshabilitada",
        )
    return user


def require_roles(*roles: TipoRol):
    """Fabrica de dependencias: solo los roles indicados pasan (RF-039)."""

    def checker(user: Usuario = Depends(get_current_user)) -> Usuario:
        if user.rol not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="El rol actual no tiene permiso para esta funcion",
            )
        return user

    return checker

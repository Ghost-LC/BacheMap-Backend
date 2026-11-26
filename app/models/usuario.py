"""Usuario y sus cuatro roles concretos (herencia de tabla unica).

Diagrama: Usuario (abstracto) <- Ciudadano, Inspector, PersonalMantenimiento,
Administrador. Una sola tabla `usuarios` con `rol` como discriminador.
"""
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..core.database import Base
from .asociaciones import cuadrilla_integrantes
from .enums import TipoRol, TipoRolType


class Usuario(Base):
    __tablename__ = "usuarios"

    id_usuario: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120))
    correo: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    contrasena: Mapped[str] = mapped_column(String(120))
    habilitado: Mapped[bool] = mapped_column(default=True)
    rol: Mapped[TipoRol] = mapped_column(TipoRolType)

    __mapper_args__ = {"polymorphic_on": "rol", "polymorphic_identity": "usuario"}

    # Relaciones inversas (lado many-to-one definido en cada clase)
    reportes = relationship(
        "Reporte",
        back_populates="reportante",
        foreign_keys="Reporte.id_reportante",
    )
    cuadrillas = relationship(
        "Cuadrilla",
        secondary=cuadrilla_integrantes,
        back_populates="integrantes",
    )

    def __repr__(self) -> str:
        return f"<Usuario {self.id_usuario} {self.correo} ({self.rol})>"


class Ciudadano(Usuario):
    """Persona que reporta danos en la via publica (A-01)."""

    __mapper_args__ = {"polymorphic_identity": "ciudadano"}


class Inspector(Usuario):
    """Personal municipal que verifica y dictamina reportes (A-02)."""

    __mapper_args__ = {"polymorphic_identity": "inspector"}


class PersonalMantenimiento(Usuario):
    """Trabajador o cuadrilla encargado de la reparacion (A-03)."""

    __mapper_args__ = {"polymorphic_identity": "mantenimiento"}


class Administrador(Usuario):
    """Responsable de la configuracion del sistema (A-04)."""

    __mapper_args__ = {"polymorphic_identity": "administrador"}

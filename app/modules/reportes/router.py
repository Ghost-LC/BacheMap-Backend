"""M2 · Registro de reportes — endpoints (RF-001 a RF-010)."""
from pathlib import Path
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...core.deps import get_current_user
from ...models import Barrio, CategoriaDano, Reporte, TipoRol, Usuario
from . import repository, service
from .schemas import FotografiaOut, ReporteOut

router = APIRouter()


def _a_out(db: Session, reporte, ver: Usuario) -> ReporteOut:
    """Construye la salida aplicando la visibilidad DA-12 (sin datos de otros)."""
    es_mio = reporte.id_reportante == ver.id_usuario
    es_rol_municipal = ver.rol in (
        TipoRol.INSPECTOR,
        TipoRol.MANTENIMIENTO,
        TipoRol.ADMINISTRADOR,
    )
    return ReporteOut(
        id_reporte=reporte.id_reporte,
        descripcion=reporte.descripcion,
        fecha_hora=reporte.fecha_hora,
        fecha_captura=reporte.fecha_captura,
        riesgo_indicado=reporte.riesgo_indicado.value,
        latitud=reporte.latitud,
        longitud=reporte.longitud,
        latitud_original=reporte.latitud_original,
        longitud_original=reporte.longitud_original,
        precision_gps=reporte.precision_gps,
        estado=reporte.estado.value,
        justificacion=reporte.justificacion,
        id_categoria=reporte.id_categoria,
        categoria=reporte.categoria.nombre,
        id_barrio=reporte.id_barrio,
        barrio=reporte.barrio.nombre if reporte.barrio else None,
        nombre_reportante=(
            reporte.reportante.nombre if (es_mio or es_rol_municipal) else None
        ),
        fotografias=[
            FotografiaOut(
                id_foto=f.id_foto,
                fecha_registro=f.fecha_registro,
                tipo=f.tipo.value,
                url=f"/api/reportes/{reporte.id_reporte}/fotografias/{f.id_foto}",
            )
            for f in reporte.fotografias
        ],
    )


@router.get("", response_model=list[ReporteOut])
def listar_reportes(
    q: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_current_user),
):
    """Listado visible para la app: el ciudadano ve los suyos y los roles
    municipales todos (DA-12). Alimenta 'Mis reportes' (RF-008 para abrir el
    detalle; RF-031 lo completa con el estado en I5)."""
    consulta = db.query(Reporte)
    if usuario.rol == TipoRol.CIUDADANO:
        consulta = consulta.filter(Reporte.id_reportante == usuario.id_usuario)
    termino = (q or "").strip()
    if termino:
        condiciones = [
            Reporte.descripcion.icontains(termino, autoescape=True),
            Reporte.categoria.has(CategoriaDano.nombre.icontains(termino, autoescape=True)),
            Reporte.barrio.has(Barrio.nombre.icontains(termino, autoescape=True)),
        ]
        numero = termino.removeprefix("#")
        if numero.isascii() and numero.isdigit() and len(numero) <= 10:
            id_reporte = int(numero)
            if 0 < id_reporte <= 2147483647:
                condiciones.append(Reporte.id_reporte == id_reporte)
        consulta = consulta.filter(or_(*condiciones))
    reportes = consulta.order_by(Reporte.fecha_hora.desc()).limit(300).all()
    return [_a_out(db, r, usuario) for r in reportes]


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ReporteOut)
async def crear_reporte(
    categoria_id: int = Form(...),
    descripcion: str = Form(...),
    latitud: float = Form(...),
    longitud: float = Form(...),
    riesgo: str = Form("NINGUNO"),
    latitud_original: float | None = Form(None),
    longitud_original: float | None = Form(None),
    precision_gps: float | None = Form(None),
    id_operacion: UUID | None = Form(None),
    fecha_captura: datetime | None = Form(None),
    fotos: list[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_current_user),
):
    """RF-001 a RF-010 · Envio completo del reporte (multipart con fotos)."""
    from ...models import TipoRol

    if usuario.rol != TipoRol.CIUDADANO:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo los ciudadanos registran reportes",
        )
    reporte = await service.crear_reporte(
        db,
        usuario,
        categoria_id=categoria_id,
        descripcion=descripcion,
        latitud=latitud,
        longitud=longitud,
        riesgo=riesgo,
        latitud_original=latitud_original,
        longitud_original=longitud_original,
        precision_gps=precision_gps,
        id_operacion=str(id_operacion) if id_operacion else None,
        fecha_captura=fecha_captura,
        fotos=fotos,
    )
    return _a_out(db, reporte, usuario)


@router.get("/operaciones/{id_operacion}", response_model=ReporteOut)
def consultar_operacion(
    id_operacion: UUID,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_current_user),
):
    """Recupera una confirmación perdida sin exponer operaciones de otras cuentas."""
    reporte = db.query(Reporte).filter_by(
        id_reportante=usuario.id_usuario, id_operacion=str(id_operacion)
    ).first()
    if reporte is None:
        raise HTTPException(status_code=404, detail="Operación no encontrada")
    return _a_out(db, reporte, usuario)


@router.get("/{id_reporte}", response_model=ReporteOut)
def detalle_reporte(
    id_reporte: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_current_user),
):
    """RF-008 · Fotografias originales con su fecha, si el rol puede verlas."""
    reporte = repository.buscar_reporte(db, id_reporte)
    if reporte is None or not service.puede_ver(db, reporte, usuario):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reporte inexistente o sin acceso",
        )
    return _a_out(db, reporte, usuario)


@router.get("/{id_reporte}/fotografias/{id_foto}")
def descargar_foto(
    id_reporte: int,
    id_foto: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_current_user),
):
    """RF-007/RF-008 · Entrega los bytes de la imagen original."""
    reporte = repository.buscar_reporte(db, id_reporte)
    if reporte is None or not service.puede_ver(db, reporte, usuario):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Reporte inexistente")
    foto = repository.buscar_foto(db, id_foto)
    if foto is None or foto.id_reporte != id_reporte:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fotografia inexistente")
    ruta = Path(foto.archivo)
    if not ruta.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Archivo no encontrado en disco")
    return FileResponse(ruta)

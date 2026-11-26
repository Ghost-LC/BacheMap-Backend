"""RF-044 · Asociacion automatica reporte -> barrio (PostGIS) y reglas del
mapa (RF-032 a RF-035).

El punto del reporte se compara con los poligonos GeoJSON guardados en
`barrios.poligono` usando ST_Contains (coordenadas en SRID 4326: lon, lat).
"""
import json
from datetime import datetime, time, timedelta, timezone

from sqlalchemy import text

from ...models import EstadoReporte, Reporte, Usuario
from . import repository
from .schemas import FotografiaMapa, MarcadorMapa, SectorMapa


def barrio_que_contiene(db, latitud: float, longitud: float) -> int | None:
    """Devuelve el id del barrio cuyo poligono contiene el punto, o None
    si la ubicacion queda fuera de todos los barrios (RF-044)."""
    fila = db.execute(
        text(
            """
            SELECT id_barrio
              FROM barrios
             WHERE ST_Contains(
                     ST_SetSRID(ST_GeomFromGeoJSON(poligono), 4326),
                     ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)
                   )
             LIMIT 1
            """
        ),
        {"lon": longitud, "lat": latitud},
    ).first()
    return fila[0] if fila else None


# --- RF-032 a RF-035 · Consultas del mapa ----------------------------------


def _limite_desde(fecha) -> datetime:
    return datetime.combine(fecha, time.min, tzinfo=timezone.utc)


def _limite_hasta(fecha) -> datetime:
    # `hasta` es el ultimo dia incluido: se compara < al dia siguiente
    return datetime.combine(
        fecha + timedelta(days=1), time.min, tzinfo=timezone.utc
    )


def _a_marcador(reporte: Reporte) -> MarcadorMapa:
    """RF-034: descripcion + fotografias viajan en el marcador; RF-032:
    sin ningun dato del reportante."""
    return MarcadorMapa(
        id_reporte=reporte.id_reporte,
        latitud=reporte.latitud,
        longitud=reporte.longitud,
        estado=reporte.estado.value,
        fecha_hora=reporte.fecha_hora,
        descripcion=reporte.descripcion,
        id_categoria=reporte.id_categoria,
        categoria=reporte.categoria.nombre,
        id_barrio=reporte.id_barrio,
        barrio=reporte.barrio.nombre if reporte.barrio else None,
        fotografias=[
            FotografiaMapa(
                id_foto=f.id_foto,
                url=f"/api/reportes/{reporte.id_reporte}/fotografias/{f.id_foto}",
            )
            for f in reporte.fotografias
        ],
    )


def marcadores(
    db,
    usuario: Usuario,
    *,
    categoria_id: int | None = None,
    desde=None,
    hasta=None,
    id_barrio: int | None = None,
    estado: str | None = None,
) -> list[MarcadorMapa]:
    """RF-032: marcadores visibles segun el rol de la sesion.

    - Roles municipales: todos los reportes.
    - Ciudadano: los suyos y los no descartados de otros, sin datos del
      reportante (la visibilidad la aplica `reportes.service.puede_ver`,
      la misma regla DA-12/RF-032 del listado).
    RF-033: los filtros recibidos se aplican combinados (AND).
    """
    # Import diferido: reportes.service ya importa a este modulo (RF-044)
    from ..reportes import service as reportes_service

    reportes = repository.reportes_filtrados(
        db,
        categoria_id=categoria_id,
        desde=_limite_desde(desde) if desde else None,
        hasta=_limite_hasta(hasta) if hasta else None,
        id_barrio=id_barrio,
        estado=EstadoReporte(estado) if estado else None,
    )
    visibles = [
        r for r in reportes if reportes_service.puede_ver(db, r, usuario)
    ]
    return [_a_marcador(r) for r in visibles]


def sectores(db) -> list[SectorMapa]:
    """RF-035: las tres zonas (barrios) con mas reportes activos."""
    return [
        SectorMapa(
            id_barrio=fila.id_barrio,
            nombre=fila.nombre,
            poligono=json.loads(fila.poligono),
            total_activos=fila.total_activos,
        )
        for fila in repository.sectores(db, limit=3)
    ]

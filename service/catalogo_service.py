# Capa: service.
# Qué hace: consulta los servicios de un destino con su tarifa neta y su disponibilidad.
# Historias: HU-007 Consultar servicios disponibles por destino.
"""Servicio del catálogo: consulta los servicios disponibles por destino y fechas."""
from datetime import date, datetime, timedelta, timezone

from domain.catalogo import Catalogo
from domain.errores import NoEncontradoError
from repository.proveedor_repository import ProveedorRepository
from repository.tarifa_repository import TarifaRepository

# Zona horaria de Colombia (UTC-5) para la fecha y hora de la consulta.
ZONA_COLOMBIA = timezone(timedelta(hours=-5))


class ConsultarCatalogoService:
    """Caso de uso de la consulta del catálogo de servicios."""

    # Recibe los repositorios de tarifas y de proveedores.
    def __init__(self, tarifas: TarifaRepository, proveedores: ProveedorRepository):
        self._tarifas = tarifas
        self._proveedores = proveedores

    # HU-007: recibe destino y fechas; devuelve destino, fechas, servicios y fechaHoraConsulta.
    def consultar(self, destino: str, fecha_inicio: date, fecha_fin: date) -> dict:
        """HU-007: servicios de proveedores activos (RN-13) del destino, con su disponibilidad (RN-20)."""
        # HU-007: destino vacío -> 400 "El campo 'destino' es obligatorio"
        Catalogo.validar_destino(destino)
        # HU-007 Caso 4: fechaFin < fechaInicio -> 400 "La fecha de fin no puede ser anterior a la fecha de inicio"
        Catalogo.validar_fechas(fecha_inicio, fecha_fin)
        servicios = []
        destino_registrado = None
        for tarifa in self._tarifas.buscar_por_destino(destino):
            proveedor = self._proveedores.buscar_por_id(tarifa["proveedorId"])
            # RN-13: se omiten los servicios de proveedores inactivos o inexistentes.
            if proveedor is None or proveedor["estado"] != "activo":
                continue
            destino_registrado = tarifa["destino"]
            servicios.append({
                "servicioId": tarifa["servicioId"],
                "tipoServicio": tarifa["tipoServicio"],
                "proveedor": proveedor["razonSocial"],
                "tarifaNetaAdulto": tarifa["tarifaNetaAdulto"],
                "tarifaNetaMenor": tarifa["tarifaNetaMenor"],
                # RN-20: disponible = False si el rango del viaje se cruza con un periodo sin cupo.
                "disponible": Catalogo.disponible(tarifa["sinCupo"], fecha_inicio, fecha_fin),
            })
        # HU-007 Caso 2: destino sin servicios (por ejemplo Tokio) -> 404 "No hay servicios disponibles para el destino"
        if not servicios:
            raise NoEncontradoError("No hay servicios disponibles para el destino")
        return {
            "destino": destino_registrado,
            "fechaInicio": fecha_inicio.isoformat(),
            "fechaFin": fecha_fin.isoformat(),
            "servicios": servicios,
            "fechaHoraConsulta": datetime.now(ZONA_COLOMBIA).replace(microsecond=0).isoformat(),
        }

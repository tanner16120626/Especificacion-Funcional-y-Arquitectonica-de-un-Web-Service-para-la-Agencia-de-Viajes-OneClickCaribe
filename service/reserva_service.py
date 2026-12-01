# Capa: service.
# Qué hace: consulta la reserva confirmada de una orden del cliente.
# Historias: HU-016 Consultar mi reserva confirmada.
"""Servicio de reservas: consulta la reserva confirmada de la orden."""
from domain.errores import NoEncontradoError, PermisoDenegadoError
from domain.reserva import Reserva
from repository.reserva_repository import ReservaRepository
from repository.venta_repository import VentaRepository


class ConsultarReservaService:
    """Caso de uso de la consulta de la reserva confirmada."""

    # Recibe los repositorios de ventas y reservas (las mismas instancias que usa HU-013 y HU-014).
    def __init__(self, ventas: VentaRepository, reservas: ReservaRepository):
        self._ventas = ventas
        self._reservas = reservas

    # HU-016: recibe el clienteId del token y el ventaId; devuelve la reserva con sus localizadores.
    def consultar(self, cliente_id: str, venta_id: str) -> dict:
        """HU-016: reserva confirmada de una orden pagada, con un localizador por servicio (RN-61, RN-62)."""
        venta = self._ventas.buscar_por_id(venta_id)
        # HU-016 Caso 4: orden inexistente -> 404 "La orden de venta no existe"
        if venta is None:
            raise NoEncontradoError("La orden de venta no existe")
        # HU-016: orden de otro cliente -> 403 "No tiene permisos para realizar esta acción"
        if venta["clienteId"] != cliente_id:
            raise PermisoDenegadoError("No tiene permisos para realizar esta acción")
        reserva = self._reservas.buscar_por_venta(venta_id)
        # RN-61 / HU-016 Caso 2: orden no pagada -> 409 "La reserva se confirma cuando la orden esté pagada en su totalidad"
        Reserva.validar_confirmada(venta, reserva)
        return Reserva.presentar(reserva)

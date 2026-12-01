# Capa: service.
# Qué hace: consulta la factura de una orden del cliente.
# Historias: HU-017 Consultar mi factura.
"""Servicio de facturación: consulta la factura de la orden."""
from domain.errores import NoEncontradoError, PermisoDenegadoError
from domain.factura import Factura
from repository.factura_repository import FacturaRepository
from repository.venta_repository import VentaRepository


class ConsultarFacturaService:
    """Caso de uso de la consulta de la factura."""

    # Recibe los repositorios de ventas y facturas (las mismas instancias que usa HU-013 y HU-014).
    def __init__(self, ventas: VentaRepository, facturas: FacturaRepository):
        self._ventas = ventas
        self._facturas = facturas

    # HU-017: recibe el clienteId del token y el ventaId; devuelve la factura.
    def consultar(self, cliente_id: str, venta_id: str) -> dict:
        """HU-017: factura de una orden pagada, a nombre del cliente titular (RN-53, RN-57)."""
        venta = self._ventas.buscar_por_id(venta_id)
        # HU-017 Caso 4: orden inexistente -> 404 "La orden de venta no existe"
        if venta is None:
            raise NoEncontradoError("La orden de venta no existe")
        # HU-017: orden de otro cliente -> 403 "No tiene permisos para realizar esta acción"
        if venta["clienteId"] != cliente_id:
            raise PermisoDenegadoError("No tiene permisos para realizar esta acción")
        factura = self._facturas.buscar_por_venta(venta_id)
        # RN-53 / HU-017 Caso 2: orden no pagada -> 409 "La factura se genera cuando la orden esté pagada en su totalidad"
        Factura.validar_emitida(venta, factura)
        return Factura.presentar(factura)

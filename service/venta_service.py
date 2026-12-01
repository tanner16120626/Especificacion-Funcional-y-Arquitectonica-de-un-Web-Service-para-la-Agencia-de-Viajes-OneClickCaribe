# Capa: service.
# Qué hace: genera la orden de venta desde una cotización aceptada y consulta el estado de la compra.
# Historias: HU-011 Confirmar mi compra y generar la orden de venta; HU-012 Consultar el estado de mi compra.
"""Servicio de ventas: genera la orden de venta y consulta el estado de la compra."""
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone

from domain.errores import ConflictoError, NoEncontradoError, PermisoDenegadoError
from domain.venta import OrdenVentaCreate, Venta
from repository.cotizacion_repository import CotizacionRepository
from repository.factura_repository import FacturaRepository
from repository.reserva_repository import ReservaRepository
from repository.venta_repository import VentaRepository

# Zona horaria de Colombia (UTC-5) para la fecha de creación de la orden.
ZONA_COLOMBIA = timezone(timedelta(hours=-5))


class GenerarOrdenVentaService:
    """Caso de uso de la confirmación de la compra."""

    # Recibe los repositorios de ventas y cotizaciones.
    def __init__(self, ventas: VentaRepository, cotizaciones: CotizacionRepository):
        self._ventas = ventas
        self._cotizaciones = cotizaciones

    # HU-011: recibe el clienteId del token y la solicitud; devuelve la orden de venta creada.
    def generar(self, cliente_id: str, datos: OrdenVentaCreate) -> dict:
        """HU-011: genera la orden con código propio (RN-32) y los precios de la cotización (RN-31, RN-33, RN-34)."""
        # RN-33: el dominio valida cotización, modalidad y fecha límite (400 con el mensaje de la historia).
        Venta.validar_solicitud(datos)
        cotizacion_id = datos.cotizacionId.strip()
        cotizacion = self._cotizaciones.buscar_por_id(cotizacion_id)
        # HU-011: cotización inexistente -> 404 "La cotización no existe"
        if cotizacion is None:
            raise NoEncontradoError("La cotización no existe")
        # HU-011: cotización de otro cliente -> 403 "No tiene permisos para realizar esta acción"
        if cotizacion["clienteId"] != cliente_id:
            raise PermisoDenegadoError("No tiene permisos para realizar esta acción")
        existente = self._ventas.buscar_por_cotizacion(cotizacion_id)
        # RN-32 / HU-011 Caso 2: una cotización genera una sola orden ->
        # 409 "La cotización ya tiene una orden de venta" con ventaId y cotizacionId en data.
        if existente:
            raise ConflictoError("La cotización ya tiene una orden de venta",
                                 {"ventaId": existente["ventaId"], "cotizacionId": existente["cotizacionId"]})
        ahora = datetime.now(ZONA_COLOMBIA).replace(microsecond=0)
        # RN-31: solo una cotización aceptada y vigente (400 con el mensaje de la historia).
        Venta.validar_cotizacion(cotizacion, ahora)
        modalidad = datos.modalidadPago.strip().lower()
        fecha_limite = datos.fechaLimiteSaldo if modalidad == "parcial" else None
        # RN-33: la fecha límite del saldo es anterior al inicio del viaje (400 con el mensaje de la historia).
        Venta.validar_fecha_limite(fecha_limite, date.fromisoformat(cotizacion["fechaInicio"]))
        venta = {
            # RN-32: código propio VEN-xxxxx (desde un servidor recién iniciado, VEN-00014).
            "ventaId": self._ventas.siguiente_venta_id(),
            "cotizacionId": cotizacion_id,
            "clienteId": cliente_id,
            # RN-34: valorTotal y segmentos se copian de la cotización y ya no cambian.
            "valorTotal": cotizacion["totalCotizacion"],
            "modalidadPago": modalidad,
            "fechaLimiteSaldo": fecha_limite.isoformat() if fecha_limite else None,
            # RN-45: la orden nace sin pagos: totalAprobado = 0 y saldoPendiente = valorTotal.
            "totalAprobado": 0,
            "saldoPendiente": cotizacion["totalCotizacion"],
            "estado": "pendiente_pago",
            "segmentos": deepcopy(cotizacion["detalle"]),
            "fechaCreacion": ahora.isoformat(),
        }
        return Venta.presentar(self._ventas.guardar(venta))


class ConsultarOrdenService:
    """Caso de uso de la consulta del estado de la compra."""

    # Recibe los repositorios de ventas, reservas y facturas.
    def __init__(self, ventas: VentaRepository, reservas: ReservaRepository, facturas: FacturaRepository):
        self._ventas = ventas
        self._reservas = reservas
        self._facturas = facturas

    # HU-012: recibe el clienteId del token y el ventaId; devuelve el estado de la compra.
    def consultar(self, cliente_id: str, venta_id: str) -> dict:
        """HU-012: total pagado, saldo, estado y si la reserva y la factura ya fueron generadas (RN-45)."""
        venta = self._ventas.buscar_por_id(venta_id)
        # HU-012 Caso 4: orden inexistente -> 404 "La orden de venta no existe"
        if venta is None:
            raise NoEncontradoError("La orden de venta no existe")
        # HU-012: orden de otro cliente -> 403 "No tiene permisos para realizar esta acción"
        if venta["clienteId"] != cliente_id:
            raise PermisoDenegadoError("No tiene permisos para realizar esta acción")
        # RN-45: totalPagado y saldo; reservaConfirmada y facturaGenerada según existan la reserva y la factura.
        return Venta.presentar_estado(venta, self._reservas.buscar_por_venta(venta_id),
                                      self._facturas.buscar_por_venta(venta_id))

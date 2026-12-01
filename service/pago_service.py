# Capa: service.
# Qué hace: procesa el pago en línea y el webhook de la pasarela, automatiza la orden pagada (liquidación,
# reserva y factura) y consulta los pagos y el saldo.
# Historias: HU-013 Pagar mi compra en línea; HU-014 Confirmar automáticamente mi pago por PSE;
# HU-015 Consultar mis pagos y mi saldo. Genera la reserva que consulta HU-016 y la factura que consulta HU-017.
"""Servicio de pagos: procesa el pago en línea y las notificaciones de la pasarela, automatiza la orden pagada
y consulta los pagos de la orden."""
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

from domain.errores import ConflictoError, NoEncontradoError, PagoRechazadoError, PermisoDenegadoError
from domain.pago import NotificacionPagoCreate, Pago, PagoCreate
from repository.cliente_repository import ClienteRepository
from repository.cotizacion_repository import CotizacionRepository
from repository.factura_repository import FacturaRepository
from repository.liquidacion_repository import LiquidacionRepository
from repository.pago_repository import PagoRepository
from repository.reserva_repository import ReservaRepository
from repository.tarifa_repository import TarifaRepository
from repository.venta_repository import VentaRepository
from service.pasarela_service import PasarelaPagosSimulada

# Zona horaria de Colombia (UTC-5) para las fechas del pago, la reserva y la factura.
ZONA_COLOMBIA = timezone(timedelta(hours=-5))


# HU-013 y HU-014: se ejecuta una sola vez, cuando un pago aprobado deja el saldo en cero.
class AutomatizarOrdenPagadaService:
    """Cuando la orden queda pagada: liquida proveedores, confirma la reserva y genera la factura."""

    # Recibe los repositorios de liquidaciones, reservas, facturas, cotizaciones, tarifas y clientes.
    def __init__(self, liquidaciones: LiquidacionRepository, reservas: ReservaRepository,
                 facturas: FacturaRepository, cotizaciones: CotizacionRepository,
                 tarifas: TarifaRepository, clientes: ClienteRepository):
        self._liquidaciones = liquidaciones
        self._reservas = reservas
        self._facturas = facturas
        self._cotizaciones = cotizaciones
        self._tarifas = tarifas
        self._clientes = clientes

    # Recibe la orden pagada y la fecha del pago; guarda liquidaciones, reserva y factura (no devuelve nada).
    def ejecutar(self, venta: dict, fecha: str) -> None:
        """RN-48, RN-49 (liquidación neta), RN-61, RN-62 (reserva con localizadores) y RN-53, RN-57 (factura)."""
        # RN-48, RN-49: liquidación a cada proveedor al valor neto; la tarifa de menor sale del catálogo del destino.
        cotizacion = self._cotizaciones.buscar_por_id(venta["cotizacionId"]) or {}
        tarifas_menor = {(t["proveedorId"], t["tipoServicio"]): t["tarifaNetaMenor"]
                         for t in self._tarifas.buscar_por_destino(cotizacion.get("destino", ""))}
        self._liquidaciones.guardar_todas(Pago.liquidar(venta, cotizacion.get("pasajeros", []), tarifas_menor))

        # RN-61, RN-62: reserva confirmada RES-xxxxx con un localizador por servicio
        # (desde un servidor recién iniciado, RES-00009 con AVI-00009-1, PRI-00009-2, PRI-00009-3 y ASS-00009-4).
        reserva_id = self._reservas.siguiente_reserva_id()
        numero_reserva = int(reserva_id.split("-")[1])
        self._reservas.guardar({
            "reservaId": reserva_id,
            "ventaId": venta["ventaId"],
            "estado": "confirmada",
            "fechaConfirmacion": fecha,
            "segmentos": [{"tipoServicio": s["tipoServicio"], "proveedor": s["proveedor"],
                           "localizador": Pago.localizador(s["proveedor"], numero_reserva, posicion)}
                          for posicion, s in enumerate(venta["segmentos"], start=1)],
        })

        # RN-53, RN-57: factura FAC-xxxxx a nombre del cliente titular (desde un servidor recién iniciado, FAC-00007).
        cliente = self._clientes.buscar_por_id(venta["clienteId"]) or {}
        factura_id = self._facturas.siguiente_factura_id()
        numero_factura = int(factura_id.split("-")[1])
        self._facturas.guardar({
            "facturaId": factura_id,
            # numeroFactura = OCC-año de emisión-número de 5 dígitos; por ejemplo OCC-2026-00007.
            "numeroFactura": f"OCC-{fecha[:4]}-{numero_factura:05d}",
            # RN-51: CUFE simulado (la integración con la DIAN no está disponible).
            "cufe": Pago.cufe_simulado(factura_id, venta["ventaId"], fecha),
            "ventaId": venta["ventaId"],
            "documentoCliente": cliente.get("documento"),
            "nombreCliente": cliente.get("nombre"),
            "valorTotal": venta["valorTotal"],
            "fechaEmision": fecha,
            "estado": "emitida",
        })


# HU-013 y HU-014 comparten esta clase para que el pago con tarjeta y el PSE apliquen la misma regla.
class AplicarPagoAprobadoService:
    """Aplica un pago aprobado a su orden; lo usan el pago en línea (HU-013) y la notificación PSE (HU-014)."""

    # Recibe el repositorio de ventas y la automatización de la orden pagada.
    def __init__(self, ventas: VentaRepository, automatizacion: AutomatizarOrdenPagadaService):
        self._ventas = ventas
        self._automatizacion = automatizacion

    # HU-013 y HU-014: recibe la orden, el monto aprobado y la fecha; devuelve la orden actualizada.
    def aplicar(self, venta: dict, monto: int, fecha: str) -> dict:
        """RN-45: recalcula el saldo; si llega a cero, la orden queda pagada y se ejecuta la automatización."""
        # RN-45: saldo = valorTotal - (totalAprobado + monto); estado pagada si el saldo es 0, si no pago_parcial.
        total_aprobado, saldo, estado_orden = Pago.aplicar_aprobado(venta, monto)
        venta = self._ventas.actualizar_pago(venta["ventaId"], total_aprobado, saldo, estado_orden)
        # Con saldo cero se liquida a los proveedores, se confirma la reserva y se genera la factura.
        if estado_orden == "pagada":
            self._automatizacion.ejecutar(venta, fecha)
        return venta


class ProcesarPagoService:
    """Caso de uso del pago en línea de una orden de venta."""

    # Recibe los repositorios, la pasarela simulada y el servicio que aplica el pago aprobado.
    def __init__(self, ventas: VentaRepository, pagos: PagoRepository, reservas: ReservaRepository,
                 facturas: FacturaRepository, pasarela: PasarelaPagosSimulada,
                 aprobacion: AplicarPagoAprobadoService):
        self._ventas = ventas
        self._pagos = pagos
        self._reservas = reservas
        self._facturas = facturas
        self._pasarela = pasarela
        self._aprobacion = aprobacion

    # HU-013: recibe el pago guardado; devuelve la respuesta del pago con el estado actual de la orden.
    def _presentar(self, pago: dict) -> dict:
        venta = self._ventas.buscar_por_id(pago["ventaId"])
        return Pago.presentar(pago, venta, self._reservas.buscar_por_venta(venta["ventaId"]),
                              self._facturas.buscar_por_venta(venta["ventaId"]))

    # HU-013: recibe el clienteId del token y el pago; devuelve ("aprobado" | "pendiente" | "repetido", datos).
    def procesar(self, cliente_id: str, datos: PagoCreate) -> Tuple[str, dict]:
        """HU-013: devuelve el resultado (aprobado, pendiente o repetido) y los datos del pago."""
        # HU-013: el dominio valida los campos (400 con el mensaje de la historia).
        Pago.validar_solicitud(datos)
        venta_id = datos.ventaId.strip()
        medio = datos.medioPago.strip().lower()
        clave = datos.claveIdempotencia.strip()
        venta = self._ventas.buscar_por_id(venta_id)
        # HU-013: orden inexistente -> 404 "La orden de venta no existe"
        if venta is None:
            raise NoEncontradoError("La orden de venta no existe")
        # HU-013: orden de otro cliente -> 403 "No tiene permisos para realizar esta acción"
        if venta["clienteId"] != cliente_id:
            raise PermisoDenegadoError("No tiene permisos para realizar esta acción")

        # HU-013: idempotencia: la misma claveIdempotencia no cobra dos veces.
        original: Optional[dict] = self._pagos.buscar_por_clave(clave)
        if original is not None:
            # Misma clave con otra orden, monto o medio -> 409 "La clave de idempotencia ya se usó en otro intento de pago"
            if not Pago.es_mismo_intento(original, venta_id, datos.monto, medio):
                raise ConflictoError("La clave de idempotencia ya se usó en otro intento de pago")
            # Mismo intento repetido -> 200 "El pago ya fue procesado con esta clave de idempotencia" con el pago original.
            return "repetido", self._presentar(original)

        # RN-44: saldo pendiente y saldo disponible (409 o 400 con el mensaje de la historia).
        Pago.validar_monto(venta, datos.monto, self._pagos.total_pse_pendiente(venta_id))
        transaccion_id = self._pagos.siguiente_transaccion_id()
        # HU-013: la pasarela simulada responde aprobado, rechazado o pendiente, o 503 si no está disponible.
        estado = self._pasarela.cobrar(medio, datos.datosPago, datos.monto, transaccion_id)
        fecha = datetime.now(ZONA_COLOMBIA).replace(microsecond=0).isoformat()
        pago = self._pagos.guardar({
            "pagoId": self._pagos.siguiente_pago_id(),
            "ventaId": venta_id,
            "transaccionId": transaccion_id,
            "medioPago": medio,
            "monto": datos.monto,
            "estado": estado,
            "claveIdempotencia": clave,
            "fechaPago": fecha,
        })
        # HU-013 Caso 4: rechazado -> 402 "La transacción fue rechazada por la entidad financiera"
        # (el pago queda registrado como rechazado y el saldo no cambia).
        if estado == "rechazado":
            raise PagoRechazadoError("La transacción fue rechazada por la entidad financiera", self._presentar(pago))
        # HU-013: aprobado -> se recalcula el saldo (RN-45) y, si llega a cero, se ejecuta la automatización.
        if estado == "aprobado":
            self._aprobacion.aplicar(venta, datos.monto, fecha)
        # HU-013: aprobado -> 201 "Pago aprobado exitosamente"; PSE pendiente -> 201
        # "Pago en proceso. Complete la operación en su banco" (los mensajes los pone el router).
        return estado, self._presentar(pago)


class ProcesarNotificacionPagoService:
    """Caso de uso de la notificación (webhook) con que la pasarela confirma un pago PSE."""

    # Recibe los repositorios, el servicio que aplica el pago aprobado y la clave compartida con la pasarela.
    def __init__(self, ventas: VentaRepository, pagos: PagoRepository, reservas: ReservaRepository,
                 facturas: FacturaRepository, aprobacion: AplicarPagoAprobadoService, clave: str):
        self._ventas = ventas
        self._pagos = pagos
        self._reservas = reservas
        self._facturas = facturas
        self._aprobacion = aprobacion
        self._clave = clave

    # HU-014: recibe el pago; devuelve pagoId, transaccionId, estadoPago, saldoPendiente, estadoOrden,
    # reservaConfirmada y facturaGenerada.
    def _presentar(self, pago: dict) -> dict:
        venta = self._ventas.buscar_por_id(pago["ventaId"])
        return Pago.presentar_notificacion(pago, venta, self._reservas.buscar_por_venta(venta["ventaId"]),
                                           self._facturas.buscar_por_venta(venta["ventaId"]))

    # HU-014: recibe la notificación; devuelve (aplicada ahora: bool, datos).
    def procesar(self, datos: NotificacionPagoCreate) -> Tuple[bool, dict]:
        """HU-014: devuelve si la notificación se aplicó ahora (False si ya estaba procesada) y el resultado."""
        # HU-014: campos, firma HMAC y estado (400 o 401 con el mensaje de la historia).
        Pago.validar_notificacion(datos, self._clave)
        pago = self._pagos.buscar_por_transaccion(datos.transaccionId.strip())
        # HU-014: transacción inexistente -> 404 "La transacción no existe"
        if pago is None:
            raise NoEncontradoError("La transacción no existe")
        # HU-014 Caso 4: monto distinto -> 400 "El monto no coincide con la transacción"
        Pago.validar_monto_notificado(pago, datos.monto)
        # HU-014 Caso 2: el pago ya no está pendiente -> 200 "La notificación ya fue procesada" (no se aplica dos veces).
        if pago["estado"] != "pendiente":
            return False, self._presentar(pago)
        estado = datos.estado.strip().lower()
        pago = self._pagos.actualizar_estado(pago["pagoId"], estado)
        # HU-014: aprobado -> se recalcula el saldo (RN-45) y, si llega a cero, se ejecuta la automatización.
        # rechazado -> el saldo no cambia y queda libre para otro pago con HU-013.
        if estado == "aprobado":
            fecha = datetime.now(ZONA_COLOMBIA).replace(microsecond=0).isoformat()
            self._aprobacion.aplicar(self._ventas.buscar_por_id(pago["ventaId"]), pago["monto"], fecha)
        # HU-014 Caso 1: 200 "Notificación procesada exitosamente" (el mensaje lo pone el router).
        return True, self._presentar(pago)


class ConsultarPagosService:
    """Caso de uso de la consulta de los pagos y el saldo de una orden."""

    # Recibe los repositorios de ventas y pagos.
    def __init__(self, ventas: VentaRepository, pagos: PagoRepository):
        self._ventas = ventas
        self._pagos = pagos

    # HU-015: recibe el clienteId del token y el ventaId; devuelve valorTotal, totalAprobado, saldoPendiente y pagos.
    def consultar(self, cliente_id: str, venta_id: str) -> dict:
        """HU-015: pagos de la orden con su estado; el saldo es el valor de la orden menos los aprobados (RN-45)."""
        venta = self._ventas.buscar_por_id(venta_id)
        # HU-015 Caso 4: orden inexistente -> 404 "La orden de venta no existe"
        if venta is None:
            raise NoEncontradoError("La orden de venta no existe")
        # HU-015: orden de otro cliente -> 403 "No tiene permisos para realizar esta acción"
        if venta["clienteId"] != cliente_id:
            raise PermisoDenegadoError("No tiene permisos para realizar esta acción")
        # RN-45: saldoPendiente = valorTotal - suma de pagos aprobados; un PSE pendiente aparece sin descontarse.
        return Pago.presentar_pagos(venta, self._pagos.listar_por_venta(venta_id))

# Capa: domain.
# Qué hace: esquemas del pago y de la notificación de la pasarela, y reglas del pago, del saldo,
# de la firma, de la liquidación a proveedores, del localizador y del CUFE simulado.
# Historias: HU-013 Pagar mi compra en línea; HU-014 Confirmar automáticamente mi pago por PSE;
# HU-015 Consultar mis pagos y mi saldo. localizador y cufe_simulado generan los datos que
# consultan HU-016 Consultar mi reserva confirmada y HU-017 Consultar mi factura.
"""Dominio de pagos: esquema del pago en línea y reglas de su procesamiento."""
import hmac
from datetime import datetime
from hashlib import sha256
from typing import Dict, List, Optional, Tuple

from pydantic import BaseModel, ConfigDict

from domain.cotizacion import Cotizacion
from domain.errores import ConflictoError, ErrorNegocio, FirmaInvalidaError

# HU-013: medios de pago permitidos.
MEDIOS_PAGO = ("pse", "tarjeta_credito", "tarjeta_debito")
# HU-013: la tarjeta llega como token de la pasarela (tok_...), nunca su número.
PREFIJO_TOKEN_TARJETA = "tok_"
# HU-013: el banco de PSE llega con el prefijo banco_.
PREFIJO_BANCO_PSE = "banco_"
# HU-013: dirección simulada donde el cliente completa el pago PSE (urlPago).
URL_PAGO_PSE = "https://pasarela.simulada/pse/"
# HU-014: resultados que puede notificar la pasarela.
ESTADOS_NOTIFICACION = ("aprobado", "rechazado")


# HU-013: cuerpo JSON del pago.
class PagoCreate(BaseModel):
    """Solicitud del cliente para pagar su orden de venta, total o por abonos."""

    ventaId: Optional[str] = None
    monto: Optional[int] = None
    medioPago: Optional[str] = None
    datosPago: Optional[str] = None
    claveIdempotencia: Optional[str] = None

    model_config = ConfigDict(json_schema_extra={"example": {
        "ventaId": "VEN-00012",
        "monto": 5000000,
        "medioPago": "tarjeta_credito",
        "datosPago": "tok_aprobado",
        "claveIdempotencia": "pago-ven-00012-abono-1",
    }})


# HU-014: cuerpo JSON del webhook que envía la pasarela.
class NotificacionPagoCreate(BaseModel):
    """Notificación (webhook) que envía la pasarela cuando el banco resuelve una transacción PSE."""

    transaccionId: Optional[str] = None
    estado: Optional[str] = None
    monto: Optional[int] = None
    firma: Optional[str] = None

    model_config = ConfigDict(json_schema_extra={"example": {
        "transaccionId": "TRX-5580003",
        "estado": "aprobado",
        "monto": 3081600,
        "firma": "3668aafc2d5651e7c08112dbc15ee40f049f718c2d716bd236fe711e4129780f",
    }})


# Recibe un texto; devuelve True si es None o solo tiene espacios.
def _vacio(valor: Optional[str]) -> bool:
    return valor is None or not str(valor).strip()


class Pago:
    """Reglas de negocio del pago en línea."""

    # HU-013: valida el pago. Recibe PagoCreate; lanza ErrorNegocio (400) si no es válido.
    @staticmethod
    def validar_solicitud(datos: PagoCreate) -> None:
        """Valida los campos del pago; la tarjeta llega como token y nunca como su número."""
        # HU-013: orden vacía -> 400 "El identificador de la orden es obligatorio"
        if _vacio(datos.ventaId):
            raise ErrorNegocio("El identificador de la orden es obligatorio")
        # HU-013: monto no enviado -> 400 "El monto es obligatorio"
        if datos.monto is None:
            raise ErrorNegocio("El monto es obligatorio")
        # HU-013: monto <= 0 -> 400 "El monto debe ser mayor que cero"
        if datos.monto <= 0:
            raise ErrorNegocio("El monto debe ser mayor que cero")
        # HU-013: medio vacío -> 400 "El medio de pago es obligatorio"
        if _vacio(datos.medioPago):
            raise ErrorNegocio("El medio de pago es obligatorio")
        medio = datos.medioPago.strip().lower()
        # HU-013: medio no permitido -> 400 "El medio de pago debe ser pse, tarjeta_credito o tarjeta_debito"
        if medio not in MEDIOS_PAGO:
            raise ErrorNegocio("El medio de pago debe ser pse, tarjeta_credito o tarjeta_debito")
        # HU-013: datos de pago vacíos -> 400 "Los datos de pago son obligatorios"
        if _vacio(datos.datosPago):
            raise ErrorNegocio("Los datos de pago son obligatorios")
        valor = datos.datosPago.strip().lower()
        # HU-013: PSE sin prefijo banco_ -> 400 "Para pagos por PSE, los datos de pago deben indicar el banco con el prefijo banco_"
        if medio == "pse" and not valor.startswith(PREFIJO_BANCO_PSE):
            raise ErrorNegocio("Para pagos por PSE, los datos de pago deben indicar el banco con el prefijo banco_")
        # HU-013: tarjeta sin token tok_ -> 400 "Los datos de la tarjeta deben ser el token de la pasarela con el prefijo tok_;
        # no envíe el número de la tarjeta"
        if medio != "pse" and not valor.startswith(PREFIJO_TOKEN_TARJETA):
            raise ErrorNegocio("Los datos de la tarjeta deben ser el token de la pasarela con el prefijo tok_; "
                               "no envíe el número de la tarjeta")
        # HU-013: clave vacía -> 400 "La clave de idempotencia es obligatoria"
        if _vacio(datos.claveIdempotencia):
            raise ErrorNegocio("La clave de idempotencia es obligatoria")

    # HU-014: recibe la clave compartida y los datos de la notificación; devuelve la firma esperada.
    @staticmethod
    def firma_notificacion(clave: str, transaccion_id: str, estado: str, monto: int) -> str:
        """Firma HMAC-SHA256 en hexadecimal de la cadena "transaccionId|estado|monto"."""
        # Firma = HMAC-SHA256 en hexadecimal de "transaccionId|estado|monto" con la clave compartida.
        mensaje = f"{transaccion_id}|{estado}|{monto}".encode("utf-8")
        return hmac.new(clave.encode("utf-8"), mensaje, sha256).hexdigest()

    # HU-014: valida el webhook. Recibe la notificación y la clave; lanza ErrorNegocio (400) o FirmaInvalidaError (401).
    @staticmethod
    def validar_notificacion(datos: "NotificacionPagoCreate", clave: str) -> None:
        """Valida los campos y la firma de la notificación enviada por la pasarela."""
        # HU-014: transacción vacía -> 400 "El identificador de la transacción es obligatorio"
        if _vacio(datos.transaccionId):
            raise ErrorNegocio("El identificador de la transacción es obligatorio")
        # HU-014: estado vacío -> 400 "El estado es obligatorio"
        if _vacio(datos.estado):
            raise ErrorNegocio("El estado es obligatorio")
        # HU-014: monto no enviado -> 400 "El monto es obligatorio"
        if datos.monto is None:
            raise ErrorNegocio("El monto es obligatorio")
        # HU-014: sin firma -> 401 "La firma de la notificación es obligatoria"
        if _vacio(datos.firma):
            raise FirmaInvalidaError("La firma de la notificación es obligatoria")
        esperada = Pago.firma_notificacion(clave, datos.transaccionId, datos.estado, datos.monto)
        # HU-014 Caso 4: firma distinta de la esperada -> 401 "La firma de la notificación no es válida"
        # (compare_digest compara en tiempo constante).
        if not hmac.compare_digest(esperada, datos.firma.strip().lower()):
            raise FirmaInvalidaError("La firma de la notificación no es válida")
        # HU-014: estado no permitido -> 400 "El estado debe ser aprobado o rechazado"
        if datos.estado.strip().lower() not in ESTADOS_NOTIFICACION:
            raise ErrorNegocio("El estado debe ser aprobado o rechazado")

    # HU-014: recibe el pago registrado y el monto notificado; lanza ErrorNegocio (400) si no coinciden.
    @staticmethod
    def validar_monto_notificado(pago: dict, monto: int) -> None:
        """El monto notificado debe coincidir con el de la transacción registrada."""
        # HU-014 Caso 4: monto distinto -> 400 "El monto no coincide con la transacción"
        if pago["monto"] != monto:
            raise ErrorNegocio("El monto no coincide con la transacción")

    # HU-014: recibe el pago, la orden, la reserva y la factura; devuelve la respuesta del webhook.
    @staticmethod
    def presentar_notificacion(pago: dict, venta: dict, reserva: Optional[dict], factura: Optional[dict]) -> dict:
        """Resultado de la notificación: el pago y el estado de su orden."""
        return {
            "pagoId": pago["pagoId"],
            "transaccionId": pago["transaccionId"],
            "estadoPago": pago["estado"],
            "saldoPendiente": venta["saldoPendiente"],
            "estadoOrden": venta["estado"],
            "reservaConfirmada": reserva is not None and reserva["estado"] == "confirmada",
            "facturaGenerada": factura is not None,
        }

    # HU-015: recibe la orden y sus pagos; devuelve los totales y la lista de pagos.
    @staticmethod
    def presentar_pagos(venta: dict, pagos: List[dict]) -> dict:
        """Pagos de la orden en orden de fecha; el saldo descuenta solo los pagos aprobados (RN-45)."""
        # RN-45: totalAprobado = suma de los pagos aprobados (un PSE pendiente o rechazado no descuenta).
        total_aprobado = sum(p["monto"] for p in pagos if p["estado"] == "aprobado")
        # Los pagos se listan en orden de fecha.
        ordenados = sorted(pagos, key=lambda p: datetime.fromisoformat(p["fechaPago"]))
        return {
            "ventaId": venta["ventaId"],
            "valorTotal": venta["valorTotal"],
            "totalAprobado": total_aprobado,
            # RN-45: saldoPendiente = valorTotal - totalAprobado.
            "saldoPendiente": venta["valorTotal"] - total_aprobado,
            "pagos": [{"pagoId": p["pagoId"], "fechaPago": p["fechaPago"], "medioPago": p["medioPago"],
                       "monto": p["monto"], "estado": p["estado"]} for p in ordenados],
        }

    # HU-013: recibe el pago original y los datos del nuevo intento; devuelve True si es el mismo intento
    # (misma orden, monto y medio). Si no, el servicio responde 409
    # "La clave de idempotencia ya se usó en otro intento de pago".
    @staticmethod
    def es_mismo_intento(pago: dict, venta_id: str, monto: int, medio: str) -> bool:
        """Una claveIdempotencia repetida solo es válida para el mismo intento de pago."""
        return pago["ventaId"] == venta_id and pago["monto"] == monto and pago["medioPago"] == medio

    # HU-013: recibe la orden, el monto y lo pendiente por PSE; lanza un error si el monto no se puede pagar.
    @staticmethod
    def validar_monto(venta: dict, monto: int, pendiente_pse: int) -> None:
        """RN-44: el pago se asocia a una orden con saldo y no supera el saldo disponible.

        El saldo disponible descuenta los pagos PSE pendientes, para no pagar dos veces el mismo dinero.
        """
        # RN-44 / HU-013: orden sin saldo -> 409 "La orden ya está pagada y no tiene saldo pendiente"
        if venta["saldoPendiente"] <= 0:
            raise ConflictoError("La orden ya está pagada y no tiene saldo pendiente")
        # RN-44 / HU-013 Caso 4: monto > saldo -> 400 "El monto supera el saldo pendiente"
        if monto > venta["saldoPendiente"]:
            raise ErrorNegocio("El monto supera el saldo pendiente")
        # Saldo disponible = saldoPendiente - pagos PSE pendientes; si el monto lo supera ->
        # 400 "El monto supera el saldo disponible, porque hay un pago PSE pendiente de confirmación"
        if monto > venta["saldoPendiente"] - pendiente_pse:
            raise ErrorNegocio("El monto supera el saldo disponible, porque hay un pago PSE pendiente de confirmación")

    # HU-013 y HU-014: recibe la orden y el monto aprobado; devuelve (totalAprobado, saldo, estado).
    @staticmethod
    def aplicar_aprobado(venta: dict, monto: int) -> Tuple[int, int, str]:
        """RN-45: recalcula el total aprobado y el saldo; con saldo cero la orden queda pagada."""
        # RN-45: totalAprobado nuevo = totalAprobado + monto; saldo = valorTotal - totalAprobado nuevo;
        # estado = "pagada" si saldo es 0, si no "pago_parcial".
        total_aprobado = venta["totalAprobado"] + monto
        saldo = venta["valorTotal"] - total_aprobado
        return total_aprobado, saldo, "pagada" if saldo == 0 else "pago_parcial"

    # HU-013 y HU-014: recibe la orden, sus pasajeros y las tarifas de menor; devuelve una liquidación por proveedor.
    @staticmethod
    def liquidar(venta: dict, pasajeros: List[dict], tarifas_menor: Dict[Tuple[str, str], int]) -> List[dict]:
        """RN-48, RN-49: liquida a cada proveedor el valor neto y retiene la comisión de la agencia."""
        liquidaciones: Dict[str, dict] = {}
        for segmento in venta["segmentos"]:
            clave = (segmento["proveedorId"], segmento["tipoServicio"])
            for pasajero in pasajeros:
                # RN-23: neto = tarifa de menor si el pasajero es menor; si no, la tarifa neta del segmento.
                neto = (tarifas_menor.get(clave, segmento["tarifaNeta"])
                        if Cotizacion.es_menor(pasajero["edad"]) else segmento["tarifaNeta"])
                # RN-22: valor cobrado al cliente = precio_venta(neto, comisión).
                cobrado = Cotizacion.precio_venta(neto, segmento["porcentajeComision"])
                fila = liquidaciones.setdefault(segmento["proveedorId"], {
                    "ventaId": venta["ventaId"], "proveedorId": segmento["proveedorId"],
                    "valorCobradoCliente": 0, "comisionRetenida": 0, "montoPagado": 0})
                # RN-48, RN-49: comisión retenida = cobrado - neto; al proveedor se le paga el neto (montoPagado).
                fila["valorCobradoCliente"] += cobrado
                fila["comisionRetenida"] += cobrado - neto
                fila["montoPagado"] += neto
        return list(liquidaciones.values())

    # HU-013 y HU-014 (consultado en HU-016): recibe el proveedor, el número de reserva y la posición del servicio;
    # devuelve el localizador.
    @staticmethod
    def localizador(proveedor: str, numero_reserva: int, posicion: int) -> str:
        """RN-62: localizador único por servicio, con las tres primeras letras del proveedor."""
        # RN-62: localizador = 3 primeras letras del proveedor en mayúscula-número de reserva (5 dígitos)-posición;
        # por ejemplo AVI-00009-1.
        return f"{proveedor[:3].upper()}-{numero_reserva:05d}-{posicion}"

    # HU-013 y HU-014 (consultado en HU-017): recibe la factura, la orden y la fecha; devuelve el CUFE simulado.
    @staticmethod
    def cufe_simulado(factura_id: str, venta_id: str, fecha_emision: str) -> str:
        """RN-51: la integración con la DIAN no está disponible; el CUFE se simula."""
        # RN-51: CUFE = "SIM-" + primeros 12 caracteres del SHA-256 de "facturaId|ventaId|fechaEmision".
        return "SIM-" + sha256(f"{factura_id}|{venta_id}|{fecha_emision}".encode("utf-8")).hexdigest()[:12]

    # HU-013: recibe el pago, la orden, la reserva y la factura; devuelve la respuesta del pago.
    @staticmethod
    def presentar(pago: dict, venta: dict, reserva: Optional[dict], factura: Optional[dict]) -> dict:
        """Resultado del pago que devuelve la API; el PSE pendiente incluye la dirección para completarlo."""
        # HU-013: un PSE pendiente devuelve urlPago para completar el pago en el banco.
        if pago["medioPago"] == "pse" and pago["estado"] == "pendiente":
            return {
                "pagoId": pago["pagoId"],
                "ventaId": pago["ventaId"],
                "transaccionId": pago["transaccionId"],
                "medioPago": pago["medioPago"],
                "monto": pago["monto"],
                "estado": pago["estado"],
                "urlPago": URL_PAGO_PSE + pago["transaccionId"],
                "saldoPendiente": venta["saldoPendiente"],
            }
        # Pago con tarjeta (aprobado o rechazado): incluye el estado de la orden, la reserva y la factura.
        return {
            "pagoId": pago["pagoId"],
            "ventaId": pago["ventaId"],
            "transaccionId": pago["transaccionId"],
            "medioPago": pago["medioPago"],
            "monto": pago["monto"],
            "estado": pago["estado"],
            "saldoPendiente": venta["saldoPendiente"],
            "estadoOrden": venta["estado"],
            "reservaConfirmada": reserva is not None and reserva["estado"] == "confirmada",
            "facturaGenerada": factura is not None,
            "fechaPago": pago["fechaPago"],
        }

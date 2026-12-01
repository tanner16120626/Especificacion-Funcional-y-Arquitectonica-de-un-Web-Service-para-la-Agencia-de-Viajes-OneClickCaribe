# Capa: domain.
# Qué hace: esquema de la orden de venta y reglas de su generación y de su presentación.
# Historias: HU-011 Confirmar mi compra y generar la orden de venta;
# HU-012 Consultar el estado de mi compra.
"""Dominio de ventas: esquema de la orden de venta y reglas de su generación."""
from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from domain.errores import ErrorNegocio

# HU-011: modalidades de pago permitidas.
MODALIDADES_PAGO = ("total", "parcial")


# HU-011: cuerpo JSON de la confirmación de compra.
class OrdenVentaCreate(BaseModel):
    """Solicitud del cliente para confirmar su compra a partir de una cotización aceptada."""

    cotizacionId: Optional[str] = None
    modalidadPago: Optional[str] = None
    fechaLimiteSaldo: Optional[date] = None

    model_config = ConfigDict(json_schema_extra={"example": {
        "cotizacionId": "COT-00045",
        "modalidadPago": "parcial",
        "fechaLimiteSaldo": "2026-11-30",
    }})


# Recibe un texto; devuelve True si es None o solo tiene espacios.
def _vacio(valor: Optional[str]) -> bool:
    return valor is None or not str(valor).strip()


class Venta:
    """Reglas de negocio de la orden de venta."""

    # HU-011: valida la solicitud. Recibe OrdenVentaCreate; lanza ErrorNegocio (400) si no es válida.
    @staticmethod
    def validar_solicitud(datos: OrdenVentaCreate) -> None:
        """Valida la cotización, la modalidad de pago y la fecha límite si el pago es parcial (RN-33)."""
        # HU-011: cotización vacía -> 400 "El identificador de la cotización es obligatorio"
        if _vacio(datos.cotizacionId):
            raise ErrorNegocio("El identificador de la cotización es obligatorio")
        # HU-011: modalidad vacía -> 400 "La modalidad de pago es obligatoria"
        if _vacio(datos.modalidadPago):
            raise ErrorNegocio("La modalidad de pago es obligatoria")
        # HU-011: modalidad no permitida -> 400 "La modalidad de pago debe ser total o parcial"
        if datos.modalidadPago.strip().lower() not in MODALIDADES_PAGO:
            raise ErrorNegocio("La modalidad de pago debe ser total o parcial")
        # RN-33 / HU-011 Caso 4: parcial sin fecha límite -> 400 "La fecha límite del saldo es obligatoria"
        if datos.modalidadPago.strip().lower() == "parcial" and datos.fechaLimiteSaldo is None:
            raise ErrorNegocio("La fecha límite del saldo es obligatoria")

    # HU-011: recibe la cotización y la fecha actual; lanza ErrorNegocio (400) si no puede generar la orden.
    @staticmethod
    def validar_cotizacion(cotizacion: dict, ahora: datetime) -> None:
        """RN-31: solo se genera la orden de una cotización aceptada y vigente."""
        # RN-31 / HU-011 Caso 4: cotización no aceptada -> 400 "Solo se genera la orden de una cotización aceptada"
        if cotizacion["estado"] != "aceptada":
            raise ErrorNegocio("Solo se genera la orden de una cotización aceptada")
        # RN-31: cotización vencida -> 400 "La cotización está vencida y no puede generar una orden de venta"
        if ahora > datetime.fromisoformat(cotizacion["vigenteHasta"]):
            raise ErrorNegocio("La cotización está vencida y no puede generar una orden de venta")

    # HU-011: recibe la fecha límite y la fecha de inicio del viaje; lanza ErrorNegocio (400) si no es válida.
    @staticmethod
    def validar_fecha_limite(fecha_limite: Optional[date], fecha_inicio_viaje: date) -> None:
        """RN-33: la fecha límite del saldo debe ser anterior a la fecha de inicio del viaje."""
        # RN-33: fecha límite >= inicio del viaje -> 400 "La fecha límite del saldo debe ser anterior a la fecha de inicio del viaje"
        if fecha_limite is not None and fecha_limite >= fecha_inicio_viaje:
            raise ErrorNegocio("La fecha límite del saldo debe ser anterior a la fecha de inicio del viaje")

    # HU-012: recibe la orden, su reserva y su factura; devuelve el estado de la compra.
    @staticmethod
    def presentar_estado(venta: dict, reserva: Optional[dict], factura: Optional[dict]) -> dict:
        """Estado completo de la compra; totalPagado solo incluye pagos aprobados por la pasarela (RN-45)."""
        # RN-45: totalPagado = suma de pagos aprobados; saldoPendiente = valorTotal - totalPagado.
        return {
            "ventaId": venta["ventaId"],
            "clienteId": venta["clienteId"],
            "valorTotal": venta["valorTotal"],
            "totalPagado": venta["totalAprobado"],
            "saldoPendiente": venta["saldoPendiente"],
            "estado": venta["estado"],
            "reservaConfirmada": reserva is not None and reserva["estado"] == "confirmada",
            "facturaGenerada": factura is not None,
        }

    # HU-011: recibe la orden guardada; devuelve los campos que pide la historia.
    @staticmethod
    def presentar(venta: dict) -> dict:
        """Datos de la orden que devuelve la API; totalPagado es el total de pagos aprobados."""
        return {
            "ventaId": venta["ventaId"],
            "cotizacionId": venta["cotizacionId"],
            "clienteId": venta["clienteId"],
            "valorTotal": venta["valorTotal"],
            "modalidadPago": venta["modalidadPago"],
            "fechaLimiteSaldo": venta["fechaLimiteSaldo"],
            "totalPagado": venta["totalAprobado"],
            "saldoPendiente": venta["saldoPendiente"],
            "estado": venta["estado"],
            "fechaCreacion": venta["fechaCreacion"],
        }

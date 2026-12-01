# Capa: repository.
# Qué hace: guarda en memoria los pagos y los busca por clave de idempotencia, transacción u orden.
# Historias: HU-013 Pagar mi compra en línea; HU-014 Confirmar automáticamente mi pago por PSE;
# HU-015 Consultar mis pagos y mi saldo.
"""Repositorio en memoria de pagos."""
from typing import List, Optional

from repository.datos_iniciales import PAGOS, copia


class PagoRepository:
    """Guarda y consulta los pagos en la base de datos temporal."""

    # Carga una copia del pago precargado PAG-00020.
    def __init__(self):
        self._pagos = copia(PAGOS)

    # HU-013: recibe la claveIdempotencia; devuelve el pago original o None.
    def buscar_por_clave(self, clave_idempotencia: str) -> Optional[dict]:
        return next((p for p in self._pagos if p["claveIdempotencia"] == clave_idempotencia), None)

    # HU-014: recibe el transaccionId; devuelve el pago o None (404 "La transacción no existe" en el servicio).
    def buscar_por_transaccion(self, transaccion_id: str) -> Optional[dict]:
        return next((p for p in self._pagos if p["transaccionId"] == transaccion_id), None)

    # HU-014: recibe el pagoId y el nuevo estado (aprobado o rechazado); devuelve el pago.
    def actualizar_estado(self, pago_id: str, estado: str) -> dict:
        pago = next(p for p in self._pagos if p["pagoId"] == pago_id)
        pago["estado"] = estado
        return pago

    # HU-015: recibe el ventaId; devuelve todos los pagos de la orden.
    def listar_por_venta(self, venta_id: str) -> List[dict]:
        return [p for p in self._pagos if p["ventaId"] == venta_id]

    # HU-013: recibe el ventaId; devuelve la suma de los pagos PSE pendientes
    # (saldo disponible = saldoPendiente - esta suma).
    def total_pse_pendiente(self, venta_id: str) -> int:
        """Suma de los pagos PSE de la orden que esperan la confirmación del banco."""
        return sum(p["monto"] for p in self._pagos
                   if p["ventaId"] == venta_id and p["medioPago"] == "pse" and p["estado"] == "pendiente")

    # HU-013: devuelve el siguiente PAG-xxxxx (el mayor + 1).
    def siguiente_pago_id(self) -> str:
        mayor = max((int(p["pagoId"].split("-")[1]) for p in self._pagos), default=0)
        return f"PAG-{mayor + 1:05d}"

    # HU-013: devuelve el siguiente TRX-xxxxxxx (el mayor + 1).
    def siguiente_transaccion_id(self) -> str:
        mayor = max((int(p["transaccionId"].split("-")[1]) for p in self._pagos), default=0)
        return f"TRX-{mayor + 1}"

    # HU-013: recibe el pago nuevo; lo guarda y lo devuelve.
    def guardar(self, pago: dict) -> dict:
        self._pagos.append(pago)
        return pago


# Instancia única: un pago de HU-013 se actualiza con HU-014 y se consulta con HU-015 en la misma sesión.
pago_repository = PagoRepository()

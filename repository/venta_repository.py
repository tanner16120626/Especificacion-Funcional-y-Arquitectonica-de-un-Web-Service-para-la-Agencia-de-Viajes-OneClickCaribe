# Capa: repository.
# Qué hace: guarda en memoria las órdenes de venta, las busca y actualiza su saldo.
# Historias: HU-011 Confirmar mi compra y generar la orden de venta; HU-012 Consultar el estado de mi compra;
# HU-013, HU-014 y HU-015 (pagos y saldo); HU-016 y HU-017 (orden pagada); HU-018 (orden de la consulta).
"""Repositorio en memoria de órdenes de venta."""
from typing import Optional

from repository.datos_iniciales import VENTAS, copia


class VentaRepository:
    """Guarda y consulta órdenes de venta en la base de datos temporal."""

    # Carga una copia de las órdenes precargadas VEN-00010, VEN-00012 y VEN-00013.
    def __init__(self):
        self._ventas = copia(VENTAS)

    # HU-012 a HU-018: recibe el ventaId; devuelve la orden o None (404 "La orden de venta no existe" en el servicio).
    def buscar_por_id(self, venta_id: str) -> Optional[dict]:
        return next((v for v in self._ventas if v["ventaId"] == venta_id), None)

    # HU-011: recibe el cotizacionId; devuelve la orden ya generada con esa cotización o None.
    def buscar_por_cotizacion(self, cotizacion_id: str) -> Optional[dict]:
        return next((v for v in self._ventas if v["cotizacionId"] == cotizacion_id), None)

    # HU-011: devuelve el siguiente VEN-xxxxx (el mayor + 1); desde un servidor recién iniciado es VEN-00014.
    def siguiente_venta_id(self) -> str:
        mayor = max((int(v["ventaId"].split("-")[1]) for v in self._ventas), default=0)
        return f"VEN-{mayor + 1:05d}"

    # HU-011: recibe la orden nueva; la guarda y la devuelve.
    def guardar(self, venta: dict) -> dict:
        self._ventas.append(venta)
        return venta

    # HU-013 y HU-014: recibe la orden, el total aprobado, el saldo y el estado (RN-45); devuelve la orden.
    def actualizar_pago(self, venta_id: str, total_aprobado: int, saldo_pendiente: int, estado: str) -> dict:
        venta = self.buscar_por_id(venta_id)
        venta.update({"totalAprobado": total_aprobado, "saldoPendiente": saldo_pendiente, "estado": estado})
        return venta


# Instancia única: la orden de HU-011 se paga con HU-013 y se consulta con HU-012 en la misma sesión.
venta_repository = VentaRepository()

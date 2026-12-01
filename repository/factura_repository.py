# Capa: repository.
# Qué hace: guarda en memoria las facturas y las busca por orden.
# Historias: HU-013 y HU-014 (la automatización genera la factura); HU-012 Consultar el estado de mi compra;
# HU-017 Consultar mi factura.
"""Repositorio en memoria de facturas."""
from typing import Optional

from repository.datos_iniciales import FACTURAS, copia


class FacturaRepository:
    """Guarda y consulta las facturas en la base de datos temporal."""

    # Carga una copia de la factura precargada FAC-00006.
    def __init__(self):
        self._facturas = copia(FACTURAS)

    # HU-012, HU-013, HU-014 y HU-017: recibe el ventaId; devuelve la factura o None (409 en HU-017).
    def buscar_por_venta(self, venta_id: str) -> Optional[dict]:
        return next((f for f in self._facturas if f["ventaId"] == venta_id), None)

    # HU-013 y HU-014: devuelve el siguiente FAC-xxxxx (el mayor + 1); desde un servidor recién iniciado es FAC-00007.
    def siguiente_factura_id(self) -> str:
        mayor = max((int(x["facturaId"].split("-")[1]) for x in self._facturas), default=0)
        return f"FAC-{mayor + 1:05d}"

    # HU-013 y HU-014: recibe la factura nueva; la guarda y la devuelve.
    def guardar(self, factura: dict) -> dict:
        self._facturas.append(factura)
        return factura


# Instancia única: la factura generada al pagar se consulta en la misma sesión con HU-017.
factura_repository = FacturaRepository()

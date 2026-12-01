# Capa: repository.
# Qué hace: guarda en memoria las reservas y las busca por orden.
# Historias: HU-013 y HU-014 (la automatización confirma la reserva); HU-012 Consultar el estado de mi compra;
# HU-016 Consultar mi reserva confirmada.
"""Repositorio en memoria de reservas."""
from typing import Optional

from repository.datos_iniciales import RESERVAS, copia


class ReservaRepository:
    """Guarda y consulta las reservas en la base de datos temporal."""

    # Carga una copia de la reserva precargada RES-00008.
    def __init__(self):
        self._reservas = copia(RESERVAS)

    # HU-012, HU-013, HU-014 y HU-016: recibe el ventaId; devuelve la reserva o None (409 en HU-016).
    def buscar_por_venta(self, venta_id: str) -> Optional[dict]:
        return next((r for r in self._reservas if r["ventaId"] == venta_id), None)

    # HU-013 y HU-014: devuelve el siguiente RES-xxxxx (el mayor + 1); desde un servidor recién iniciado es RES-00009.
    def siguiente_reserva_id(self) -> str:
        mayor = max((int(x["reservaId"].split("-")[1]) for x in self._reservas), default=0)
        return f"RES-{mayor + 1:05d}"

    # HU-013 y HU-014: recibe la reserva nueva; la guarda y la devuelve.
    def guardar(self, reserva: dict) -> dict:
        self._reservas.append(reserva)
        return reserva


# Instancia única: la reserva confirmada al pagar se consulta en la misma sesión con HU-016.
reserva_repository = ReservaRepository()

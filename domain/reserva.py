# Capa: domain.
# Qué hace: reglas de la consulta de la reserva confirmada y su presentación.
# Historias: HU-016 Consultar mi reserva confirmada.
"""Dominio de reservas: reglas de la consulta de la reserva confirmada."""
from typing import Optional

from domain.errores import ConflictoError


class Reserva:
    """Reglas de negocio de la reserva de la orden de venta."""

    # HU-016: recibe la orden y su reserva; lanza ConflictoError (409) si la reserva aún no existe.
    @staticmethod
    def validar_confirmada(venta: dict, reserva: Optional[dict]) -> None:
        """RN-61: la reserva solo existe para órdenes pagadas en su totalidad (RN-45)."""
        # RN-61 / HU-016 Caso 2: orden no pagada o sin reserva confirmada ->
        # 409 "La reserva se confirma cuando la orden esté pagada en su totalidad"
        if venta["estado"] != "pagada" or reserva is None or reserva["estado"] != "confirmada":
            raise ConflictoError("La reserva se confirma cuando la orden esté pagada en su totalidad")

    # HU-016: recibe la reserva; devuelve reservaId, ventaId, estado, segmentos y fechaConfirmacion.
    @staticmethod
    def presentar(reserva: dict) -> dict:
        """Reserva con un localizador por servicio (RN-62)."""
        return {
            "reservaId": reserva["reservaId"],
            "ventaId": reserva["ventaId"],
            "estado": reserva["estado"],
            # RN-62: cada segmento lleva su tipo de servicio, la razón social del proveedor y su localizador.
            "segmentos": [{"tipoServicio": s["tipoServicio"], "proveedor": s["proveedor"],
                           "localizador": s["localizador"]} for s in reserva["segmentos"]],
            "fechaConfirmacion": reserva["fechaConfirmacion"],
        }

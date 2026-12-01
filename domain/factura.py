# Capa: domain.
# Qué hace: reglas de la consulta de la factura y su presentación.
# Historias: HU-017 Consultar mi factura.
"""Dominio de facturación: reglas de la consulta de la factura de la orden."""
from typing import Optional

from domain.errores import ConflictoError


class Factura:
    """Reglas de negocio de la factura de la orden de venta."""

    # HU-017: recibe la orden y su factura; lanza ConflictoError (409) si la factura aún no existe.
    @staticmethod
    def validar_emitida(venta: dict, factura: Optional[dict]) -> None:
        """RN-53: la factura solo existe para órdenes pagadas en su totalidad."""
        # RN-53 / HU-017 Caso 2: orden no pagada o sin factura ->
        # 409 "La factura se genera cuando la orden esté pagada en su totalidad"
        if venta["estado"] != "pagada" or factura is None:
            raise ConflictoError("La factura se genera cuando la orden esté pagada en su totalidad")

    # HU-017: recibe la factura; devuelve los 9 campos de la historia.
    @staticmethod
    def presentar(factura: dict) -> dict:
        """Factura a nombre del cliente titular (RN-57), con el CUFE simulado (RN-51)."""
        return {
            "facturaId": factura["facturaId"],
            "numeroFactura": factura["numeroFactura"],
            "cufe": factura["cufe"],
            "ventaId": factura["ventaId"],
            # RN-57: la factura está a nombre del cliente titular (documento y nombre).
            "documentoCliente": factura["documentoCliente"],
            "nombreCliente": factura["nombreCliente"],
            "valorTotal": factura["valorTotal"],
            "fechaEmision": factura["fechaEmision"],
            "estado": factura["estado"],
        }

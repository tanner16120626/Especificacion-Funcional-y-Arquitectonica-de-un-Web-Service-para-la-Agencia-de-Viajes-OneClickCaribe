# Capa: repository.
# Qué hace: guarda en memoria las liquidaciones a proveedores (RN-48, RN-49).
# Historias: HU-013 Pagar mi compra en línea; HU-014 Confirmar automáticamente mi pago por PSE.
"""Repositorio en memoria de las liquidaciones a proveedores."""
from typing import List

from repository.datos_iniciales import LIQUIDACIONES, copia


class LiquidacionRepository:
    """Guarda las liquidaciones a proveedores en la base de datos temporal."""

    # Carga una copia de las liquidaciones precargadas de VEN-00010.
    def __init__(self):
        self._liquidaciones = copia(LIQUIDACIONES)

    # HU-013 y HU-014: recibe la lista de liquidaciones de una orden pagada; las guarda y las devuelve.
    def guardar_todas(self, liquidaciones: List[dict]) -> List[dict]:
        self._liquidaciones.extend(liquidaciones)
        return liquidaciones


# Instancia única compartida por HU-013 y HU-014.
liquidacion_repository = LiquidacionRepository()

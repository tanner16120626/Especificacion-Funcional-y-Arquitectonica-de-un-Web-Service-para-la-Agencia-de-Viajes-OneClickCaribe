# Capa: repository.
# Qué hace: consulta en memoria las tarifas netas de los servicios por destino.
# Historias: HU-007 Consultar servicios disponibles por destino; HU-008 Solicitar cotización;
# HU-013 y HU-014 (tarifa de menor para la liquidación).
"""Repositorio en memoria de las tarifas de los servicios del catálogo."""
from typing import List

from repository.datos_iniciales import TARIFAS, copia


# Recibe un destino; devuelve el texto en minúsculas y sin espacios repetidos, para comparar destinos.
def normalizar_destino(destino: str) -> str:
    """Compara destinos sin distinguir mayúsculas ni espacios."""
    return " ".join((destino or "").split()).casefold()


class TarifaRepository:
    """Consulta las tarifas de los servicios en la base de datos temporal."""

    # Carga una copia de las tarifas precargadas SRV-001 a SRV-005.
    def __init__(self):
        self._tarifas = copia(TARIFAS)

    # HU-007, HU-008, HU-013 y HU-014: recibe un destino; devuelve sus tarifas (sin distinguir mayúsculas).
    def buscar_por_destino(self, destino: str) -> List[dict]:
        buscado = normalizar_destino(destino)
        return [t for t in self._tarifas if normalizar_destino(t["destino"]) == buscado]


# Instancia única compartida por todos los routers.
tarifa_repository = TarifaRepository()

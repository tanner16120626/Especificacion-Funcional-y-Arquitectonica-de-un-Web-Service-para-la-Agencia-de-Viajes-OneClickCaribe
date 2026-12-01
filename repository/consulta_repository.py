# Capa: repository.
# Qué hace: guarda en memoria las consultas posventa, las busca por id y las actualiza.
# Historias: HU-018 Registrar una consulta posventa; HU-019 Responder y cerrar una consulta posventa.
"""Repositorio en memoria de consultas posventa."""
from typing import Optional

from repository.datos_iniciales import CONSULTAS_POSVENTA, copia


class ConsultaRepository:
    """Guarda, consulta y actualiza las consultas posventa en la base de datos temporal."""

    # Carga una copia de las consultas precargadas CON-00019, CON-00021 y CON-00022.
    def __init__(self):
        self._consultas = copia(CONSULTAS_POSVENTA)

    # HU-019: recibe el consultaId; devuelve la consulta o None (404 "La consulta no existe" en el servicio).
    def buscar_por_id(self, consulta_id: str) -> Optional[dict]:
        return next((c for c in self._consultas if c["consultaId"] == consulta_id), None)

    # HU-019: recibe el consultaId y los cambios (estado, respuesta, asesor, fechaRespuesta); devuelve la consulta.
    def actualizar(self, consulta_id: str, cambios: dict) -> dict:
        consulta = self.buscar_por_id(consulta_id)
        consulta.update(cambios)
        return consulta

    # HU-018: devuelve el siguiente CON-xxxxx (el mayor + 1); desde un servidor recién iniciado es CON-00023.
    def siguiente_consulta_id(self) -> str:
        mayor = max((int(x["consultaId"].split("-")[1]) for x in self._consultas), default=0)
        return f"CON-{mayor + 1:05d}"

    # HU-018: recibe la consulta nueva; la guarda y la devuelve.
    def guardar(self, consulta: dict) -> dict:
        self._consultas.append(consulta)
        return consulta


# Instancia única compartida por HU-018 y HU-019: una consulta registrada en la sesión se puede responder.
consulta_repository = ConsultaRepository()

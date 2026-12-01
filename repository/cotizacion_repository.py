# Capa: repository.
# Qué hace: guarda en memoria las cotizaciones, las busca por id y registra la respuesta del cliente.
# Historias: HU-008 Solicitar cotización y recibirla automáticamente; HU-009 Consultar mi cotización;
# HU-010 Responder a mi cotización; HU-011 Confirmar mi compra (lee la cotización aceptada);
# HU-013 y HU-014 (pasajeros y destino para la liquidación).
"""Repositorio en memoria de cotizaciones."""
from typing import Optional

from repository.datos_iniciales import COTIZACIONES, copia


class CotizacionRepository:
    """Guarda y consulta cotizaciones en la base de datos temporal."""

    # Carga una copia de las cotizaciones precargadas COT-00031, COT-00040, COT-00044, COT-00045 y COT-00046.
    def __init__(self):
        self._cotizaciones = copia(COTIZACIONES)

    # HU-008: devuelve el siguiente COT-xxxxx (el mayor + 1).
    def siguiente_cotizacion_id(self) -> str:
        mayor = max((int(c["cotizacionId"].split("-")[1]) for c in self._cotizaciones), default=0)
        return f"COT-{mayor + 1:05d}"

    # HU-008: recibe la cotización calculada; la guarda y la devuelve.
    def guardar(self, cotizacion: dict) -> dict:
        self._cotizaciones.append(cotizacion)
        return cotizacion

    # HU-009, HU-010, HU-011, HU-013 y HU-014: recibe el cotizacionId; devuelve la cotización o None.
    def buscar_por_id(self, cotizacion_id: str) -> Optional[dict]:
        return next((c for c in self._cotizaciones if c["cotizacionId"] == cotizacion_id), None)

    # Recibe el cotizacionId y el nuevo estado; lo guarda y devuelve la cotización.
    def actualizar_estado(self, cotizacion_id: str, estado: str) -> dict:
        cotizacion = self.buscar_por_id(cotizacion_id)
        cotizacion["estado"] = estado
        return cotizacion

    # HU-010: recibe la respuesta (aceptada o rechazada), el motivo y la fecha; el estado pasa a ser la respuesta.
    def registrar_respuesta(self, cotizacion_id: str, respuesta: str, motivo: Optional[str], fecha_respuesta: str) -> dict:
        """Guarda la respuesta del cliente; el estado de la cotización pasa a ser la respuesta."""
        cotizacion = self.buscar_por_id(cotizacion_id)
        cotizacion["respuesta"] = respuesta
        cotizacion["motivo"] = motivo
        cotizacion["estado"] = respuesta
        cotizacion["fechaRespuesta"] = fecha_respuesta
        return cotizacion


# Instancia única compartida por todos los routers.
cotizacion_repository = CotizacionRepository()

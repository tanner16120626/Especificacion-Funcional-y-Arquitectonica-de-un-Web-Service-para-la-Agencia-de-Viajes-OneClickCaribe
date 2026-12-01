# Capa: domain.
# Qué hace: reglas del catálogo de servicios: destino obligatorio, rango de fechas y cupo.
# Historias: HU-007 Consultar servicios disponibles por destino;
# HU-008 Solicitar cotización y recibirla automáticamente (reutiliza la regla de cupo RN-20).
"""Dominio del catálogo: reglas de fechas y de disponibilidad de los servicios."""
from datetime import date
from typing import List

from domain.errores import ErrorNegocio


class Catalogo:
    """Reglas de negocio del catálogo de servicios."""

    # HU-007: valida el destino de la consulta. Recibe el destino; no devuelve nada si es válido.
    @staticmethod
    def validar_destino(destino: str) -> None:
        # HU-007: destino vacío -> 400 "El campo 'destino' es obligatorio"
        if destino is None or not destino.strip():
            raise ErrorNegocio("El campo 'destino' es obligatorio")

    # HU-007: valida el rango de fechas. Recibe fecha de inicio y de fin; no devuelve nada si es válido.
    @staticmethod
    def validar_fechas(fecha_inicio: date, fecha_fin: date) -> None:
        # HU-007 Caso 4: fechaFin anterior a fechaInicio -> 400 "La fecha de fin no puede ser anterior a la fecha de inicio"
        if fecha_fin < fecha_inicio:
            raise ErrorNegocio("La fecha de fin no puede ser anterior a la fecha de inicio")

    # HU-007 y HU-008: recibe los periodos sin cupo del servicio y el rango del viaje;
    # devuelve True si el servicio tiene cupo en todo el rango.
    @staticmethod
    def disponible(sin_cupo: List[dict], fecha_inicio: date, fecha_fin: date) -> bool:
        """RN-20: el servicio no está disponible si el rango del viaje se cruza con un periodo sin cupo."""
        for periodo in sin_cupo or []:
            desde = date.fromisoformat(periodo["desde"])
            hasta = date.fromisoformat(periodo["hasta"])
            # RN-20: hay cruce si inicio_viaje <= fin_sin_cupo y fin_viaje >= inicio_sin_cupo -> no disponible.
            if fecha_inicio <= hasta and fecha_fin >= desde:
                return False
        return True

# Capa: domain.
# Qué hace: esquemas de la cotización, validaciones de la solicitud, cálculo del precio y vigencia.
# Historias: HU-008 Solicitar cotización y recibirla automáticamente; HU-009 Consultar mi cotización;
# HU-010 Responder a mi cotización. precio_venta y es_menor también se usan en la liquidación
# a proveedores de HU-013 y HU-014.
"""Dominio de cotizaciones: esquema de la solicitud, validaciones, cálculo del precio y vigencia."""
from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict

from domain.errores import ErrorNegocio

# HU-008: servicios que se pueden cotizar.
SERVICIOS_COTIZABLES = ("tiquete_aereo", "hospedaje", "traslado", "asistencia_medica")
# HU-010: respuestas posibles del cliente.
RESPUESTAS_COTIZACION = ("aceptada", "rechazada")
# HU-008: edad máxima permitida de un pasajero.
EDAD_MAXIMA = 120
# RN-23: desde los 18 años el pasajero paga tarifa de adulto.
EDAD_MAYORIA = 18


# HU-010: cuerpo JSON de la respuesta del cliente.
class RespuestaCotizacion(BaseModel):
    """Respuesta del cliente a su cotización. El motivo es obligatorio si la rechaza (RN-30)."""

    respuesta: Optional[str] = None
    motivo: Optional[str] = None

    model_config = ConfigDict(json_schema_extra={"example": {"respuesta": "aceptada", "motivo": None}})


# HU-008: pasajero de la solicitud (solo nombre y edad).
class PasajeroCotizacion(BaseModel):
    """Pasajero de la cotización: solo nombre y edad (Ley 1581 de 2012)."""

    nombre: Optional[str] = None
    edad: Optional[int] = None


# HU-008: cuerpo JSON de la solicitud de cotización.
class CotizacionCreate(BaseModel):
    """Solicitud de cotización del cliente. El cliente se identifica por su token, no por el cuerpo."""

    destino: Optional[str] = None
    fechaInicio: Optional[date] = None
    fechaFin: Optional[date] = None
    pasajeros: Optional[List[PasajeroCotizacion]] = None
    servicios: Optional[List[str]] = None
    tipoAcomodacion: Optional[str] = None

    model_config = ConfigDict(json_schema_extra={"example": {
        "destino": "Cancún",
        "fechaInicio": "2026-12-10",
        "fechaFin": "2026-12-15",
        "pasajeros": [
            {"nombre": "María Fernanda Rojas Díaz", "edad": 32},
            {"nombre": "Andrés Felipe Rojas", "edad": 33},
        ],
        "servicios": ["tiquete_aereo", "hospedaje", "traslado", "asistencia_medica"],
        "tipoAcomodacion": "doble",
    }})


# Recibe un texto; devuelve True si es None o solo tiene espacios.
def _vacio(valor: Optional[str]) -> bool:
    return valor is None or not str(valor).strip()


class Cotizacion:
    """Reglas de negocio de la cotización."""

    # HU-008: recibe la solicitud; devuelve los servicios en minúsculas, sin vacíos ni repetidos.
    @staticmethod
    def servicios_solicitados(datos: CotizacionCreate) -> List[str]:
        """Servicios pedidos, sin vacíos ni repetidos, en el orden de la solicitud."""
        servicios = []
        for servicio in datos.servicios or []:
            if not _vacio(servicio) and servicio.strip().lower() not in servicios:
                servicios.append(servicio.strip().lower())
        return servicios

    # HU-008: valida la solicitud. Recibe la solicitud y la fecha de hoy; lanza ErrorNegocio (400) si no es válida.
    @staticmethod
    def validar_solicitud(datos: CotizacionCreate, hoy: date) -> None:
        """Valida fechas, pasajeros (RN-07), servicios (RN-10) y acomodación (RN-09)."""
        # HU-008: destino vacío -> 400 "El destino es obligatorio"
        if _vacio(datos.destino):
            raise ErrorNegocio("El destino es obligatorio")
        # HU-008 Caso 4: fechaInicio hoy o pasada -> 400 "La fecha de inicio debe ser posterior a hoy"
        if datos.fechaInicio is None or datos.fechaInicio <= hoy:
            raise ErrorNegocio("La fecha de inicio debe ser posterior a hoy")
        # HU-008: fechaFin <= fechaInicio -> 400 "La fecha de fin debe ser posterior a la fecha de inicio"
        if datos.fechaFin is None or datos.fechaFin <= datos.fechaInicio:
            raise ErrorNegocio("La fecha de fin debe ser posterior a la fecha de inicio")
        pasajeros = datos.pasajeros or []
        # RN-07: sin pasajeros -> 400 "Debe registrar al menos un pasajero"
        if not pasajeros:
            raise ErrorNegocio("Debe registrar al menos un pasajero")
        # RN-07: pasajero sin nombre -> 400 "El nombre de cada pasajero es obligatorio"
        if any(_vacio(p.nombre) for p in pasajeros):
            raise ErrorNegocio("El nombre de cada pasajero es obligatorio")
        # RN-07 / HU-008 Caso 4: pasajero sin edad -> 400 "La edad de cada pasajero es obligatoria"
        if any(p.edad is None for p in pasajeros):
            raise ErrorNegocio("La edad de cada pasajero es obligatoria")
        # RN-07: 0 <= edad <= 120; si no -> 400 "La edad de cada pasajero debe estar entre 0 y 120"
        if any(not 0 <= p.edad <= EDAD_MAXIMA for p in pasajeros):
            raise ErrorNegocio("La edad de cada pasajero debe estar entre 0 y 120")
        servicios = Cotizacion.servicios_solicitados(datos)
        # RN-10 / HU-008 Caso 4: lista vacía -> 400 "Debe solicitar al menos un servicio"
        if not servicios:
            raise ErrorNegocio("Debe solicitar al menos un servicio")
        # HU-008: servicio no cotizable -> 400 "Los servicios deben ser tiquete_aereo, hospedaje, traslado o asistencia_medica"
        if any(s not in SERVICIOS_COTIZABLES for s in servicios):
            raise ErrorNegocio("Los servicios deben ser tiquete_aereo, hospedaje, traslado o asistencia_medica")
        # RN-09: hospedaje sin acomodación -> 400 "El tipo de acomodación es obligatorio cuando se solicita hospedaje"
        if "hospedaje" in servicios and _vacio(datos.tipoAcomodacion):
            raise ErrorNegocio("El tipo de acomodación es obligatorio cuando se solicita hospedaje")

    # HU-008: recibe el proveedor; devuelve su porcentaje de comisión.
    @staticmethod
    def porcentaje_comision(proveedor: dict) -> float:
        """RN-22: las aerolíneas tienen comisión 0; los demás, la comisión pactada (HU-005)."""
        # RN-22: aerolínea -> comisión 0 (el tiquete aéreo va al valor neto).
        if proveedor.get("tipoProveedor") == "aerolinea":
            return 0
        return proveedor["porcentajeComision"]

    # HU-008, HU-013, HU-014: recibe la tarifa neta y el porcentaje; devuelve el precio al cliente en pesos.
    @staticmethod
    def precio_venta(tarifa_neta: int, porcentaje: float) -> int:
        """Tarifa neta más el porcentaje de comisión, en pesos enteros."""
        # RN-22: precio al cliente = redondeo(neto * (100 + comisión) / 100); por ejemplo 1.450.000 * 1,12 = 1.624.000.
        return round(tarifa_neta * (100 + porcentaje) / 100)

    # HU-008, HU-013, HU-014: recibe la edad; devuelve True si es menor de edad.
    @staticmethod
    def es_menor(edad: int) -> bool:
        """RN-23: los menores de 18 años usan la tarifa de menor."""
        # RN-23: menor de 18 años -> tarifa neta de menor.
        return edad < EDAD_MAYORIA

    # HU-008: recibe los pasajeros y los servicios con sus tarifas; devuelve pasajeros con su valor,
    # detalle por servicio, valorPorPasajero, totalCotizacion y comisionTotal.
    @staticmethod
    def calcular(pasajeros: List[PasajeroCotizacion], servicios: List[dict]) -> dict:
        """Calcula el valor de cada pasajero (RN-06), el valor por pasajero, el total y la comisión.

        valorPorPasajero es el valor de un adulto, o el de un menor si no viaja ningún adulto.

        Cada servicio trae tipoServicio, proveedorId, proveedor, tarifaNetaAdulto, tarifaNetaMenor
        y porcentajeComision.
        """
        # Detalle por servicio con el precio de un adulto: precioVentaPorPasajero = precio_venta(tarifaNetaAdulto, comisión).
        detalle = [{
            "tipoServicio": s["tipoServicio"],
            "proveedorId": s["proveedorId"],
            "proveedor": s["proveedor"],
            "tarifaNeta": s["tarifaNetaAdulto"],
            "porcentajeComision": s["porcentajeComision"],
            "precioVentaPorPasajero": Cotizacion.precio_venta(s["tarifaNetaAdulto"], s["porcentajeComision"]),
        } for s in servicios]
        # RN-06: valor de cada pasajero = suma de precio_venta(tarifa de adulto o de menor, comisión) de cada servicio.
        valores, comision_total = [], 0
        for pasajero in pasajeros:
            valor = 0
            for s in servicios:
                tarifa = s["tarifaNetaMenor"] if Cotizacion.es_menor(pasajero.edad) else s["tarifaNetaAdulto"]
                precio = Cotizacion.precio_venta(tarifa, s["porcentajeComision"])
                valor += precio
                # Comisión de la agencia = precio al cliente - tarifa neta, acumulada por pasajero y servicio.
                comision_total += precio - tarifa
            valores.append({"nombre": pasajero.nombre.strip(), "edad": pasajero.edad, "valor": valor})
        # valorPorPasajero = valor de un adulto, o el de un menor si no viaja ningún adulto.
        valor_adulto = sum(d["precioVentaPorPasajero"] for d in detalle)
        valor_menor = sum(Cotizacion.precio_venta(s["tarifaNetaMenor"], s["porcentajeComision"]) for s in servicios)
        viaja_adulto = any(not Cotizacion.es_menor(p.edad) for p in pasajeros)
        return {
            "pasajeros": valores,
            "detalle": detalle,
            "valorPorPasajero": valor_adulto if viaja_adulto else valor_menor,
            # totalCotizacion = suma del valor de todos los pasajeros.
            "totalCotizacion": sum(p["valor"] for p in valores),
            "comisionTotal": comision_total,
        }

    # HU-009 y HU-010: recibe la cotización y la fecha actual; devuelve el estado que se informa.
    @staticmethod
    def estado_actual(cotizacion: dict, ahora: datetime) -> str:
        """RN-28: una cotización emitida cuya vigencia ya pasó se informa como vencida."""
        # RN-28: una cotización emitida cuya vigencia ya pasó se informa como "vencida".
        if cotizacion["estado"] == "emitida" and ahora > datetime.fromisoformat(cotizacion["vigenteHasta"]):
            return "vencida"
        return cotizacion["estado"]

    # HU-008 y HU-009: recibe la cotización guardada; devuelve los campos que pide la historia, sin los internos.
    @staticmethod
    def presentar(cotizacion: dict) -> dict:
        """Datos de la cotización que devuelve la API, sin los campos internos."""
        return {
            "cotizacionId": cotizacion["cotizacionId"],
            "clienteId": cotizacion["clienteId"],
            "destino": cotizacion["destino"],
            "fechaInicio": cotizacion["fechaInicio"],
            "fechaFin": cotizacion["fechaFin"],
            "cantidadPasajeros": cotizacion["cantidadPasajeros"],
            "pasajeros": [{"nombre": p["nombre"], "edad": p["edad"], "valor": p["valor"]} for p in cotizacion["pasajeros"]],
            "detalle": [{clave: d[clave] for clave in ("tipoServicio", "proveedor", "tarifaNeta", "porcentajeComision",
                                                       "precioVentaPorPasajero")} for d in cotizacion["detalle"]],
            "valorPorPasajero": cotizacion["valorPorPasajero"],
            "totalCotizacion": cotizacion["totalCotizacion"],
            "fechaEmision": cotizacion["fechaEmision"],
            "vigenteHasta": cotizacion["vigenteHasta"],
            "estado": cotizacion["estado"],
        }

    # HU-010: valida la respuesta. Recibe RespuestaCotizacion; lanza ErrorNegocio (400) si no es válida.
    @staticmethod
    def validar_respuesta(datos: RespuestaCotizacion) -> None:
        """La respuesta debe ser aceptada o rechazada; si rechaza, el motivo es obligatorio (RN-30)."""
        # HU-010: respuesta vacía -> 400 "La respuesta es obligatoria"
        if _vacio(datos.respuesta):
            raise ErrorNegocio("La respuesta es obligatoria")
        respuesta = datos.respuesta.strip().lower()
        # HU-010: respuesta no permitida -> 400 "La respuesta debe ser aceptada o rechazada"
        if respuesta not in RESPUESTAS_COTIZACION:
            raise ErrorNegocio("La respuesta debe ser aceptada o rechazada")
        # RN-30: rechazo sin motivo -> 400 "El motivo del rechazo es obligatorio"
        if respuesta == "rechazada" and _vacio(datos.motivo):
            raise ErrorNegocio("El motivo del rechazo es obligatorio")

    # HU-010: recibe el estado actual de la cotización; lanza ErrorNegocio (400) si no se puede responder.
    @staticmethod
    def validar_respondible(estado_actual: str) -> None:
        """Solo se responde una cotización emitida y vigente (RN-26, RN-28)."""
        # RN-28: cotización vencida -> 400 "La cotización está vencida y no puede responderse"
        if estado_actual == "vencida":
            raise ErrorNegocio("La cotización está vencida y no puede responderse")
        # RN-26: solo se responde una cotización emitida -> 400 "La cotización ya fue respondida"
        if estado_actual != "emitida":
            raise ErrorNegocio("La cotización ya fue respondida")

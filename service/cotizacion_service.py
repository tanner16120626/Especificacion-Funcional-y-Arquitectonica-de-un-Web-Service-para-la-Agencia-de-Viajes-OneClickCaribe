# Capa: service.
# Qué hace: casos de uso de la cotización: generación automática, consulta y respuesta del cliente.
# Historias: HU-008 Solicitar cotización y recibirla automáticamente; HU-009 Consultar mi cotización;
# HU-010 Responder a mi cotización.
"""Servicio de cotizaciones: genera la cotización automática con el catálogo y las reglas del dominio."""
from datetime import datetime, timedelta, timezone

from domain.catalogo import Catalogo
from domain.cotizacion import Cotizacion, CotizacionCreate, RespuestaCotizacion
from domain.errores import ConflictoError, NoEncontradoError, PermisoDenegadoError
from repository.cliente_repository import ClienteRepository
from repository.cotizacion_repository import CotizacionRepository
from repository.proveedor_repository import ProveedorRepository
from repository.tarifa_repository import TarifaRepository

# Zona horaria de Colombia (UTC-5) para la emisión y la vigencia.
ZONA_COLOMBIA = timezone(timedelta(hours=-5))


class GenerarCotizacionService:
    """Caso de uso de la solicitud de cotización."""

    # Recibe los repositorios de cotizaciones, clientes, proveedores y tarifas.
    def __init__(self, cotizaciones: CotizacionRepository, clientes: ClienteRepository,
                 proveedores: ProveedorRepository, tarifas: TarifaRepository):
        self._cotizaciones = cotizaciones
        self._clientes = clientes
        self._proveedores = proveedores
        self._tarifas = tarifas

    # HU-008: recibe el destino; devuelve (tarifa, proveedor) de los proveedores activos, en orden de servicioId.
    def _ofertas_activas(self, destino: str) -> list:
        """Tarifas del destino cuyo proveedor está activo (RN-13), en orden de servicioId."""
        ofertas = []
        for tarifa in sorted(self._tarifas.buscar_por_destino(destino), key=lambda t: t["servicioId"]):
            proveedor = self._proveedores.buscar_por_id(tarifa["proveedorId"])
            # RN-13: solo se cotizan servicios de proveedores activos.
            if proveedor is not None and proveedor["estado"] == "activo":
                ofertas.append((tarifa, proveedor))
        return ofertas

    # HU-008: recibe el clienteId del token y la solicitud; devuelve la cotización emitida.
    def generar(self, cliente_id: str, datos: CotizacionCreate) -> dict:
        """HU-008: cotiza por pasajero con la tarifa vigente y la comisión pactada (RN-06, RN-22, RN-23, RN-26)."""
        ahora = datetime.now(ZONA_COLOMBIA).replace(microsecond=0)
        # RN-07, RN-09, RN-10: el dominio valida la solicitud (400 con el mensaje de la historia).
        Cotizacion.validar_solicitud(datos, ahora.date())
        # HU-008: cliente del token no encontrado -> 404 "El cliente no se encuentra registrado"
        if self._clientes.buscar_por_id(cliente_id) is None:
            raise NoEncontradoError("El cliente no se encuentra registrado")
        ofertas = self._ofertas_activas(datos.destino)
        # HU-008: destino sin proveedores activos -> 404 "No hay servicios disponibles para el destino"
        if not ofertas:
            raise NoEncontradoError("No hay servicios disponibles para el destino")
        servicios = []
        for tipo in Cotizacion.servicios_solicitados(datos):
            oferta = next(((t, p) for t, p in ofertas if t["tipoServicio"] == tipo), None)
            # RN-20 / HU-008 Caso 2: servicio sin oferta o sin cupo en las fechas ->
            # 409 "Uno de los servicios no tiene disponibilidad para las fechas solicitadas"
            if oferta is None or not Catalogo.disponible(oferta[0]["sinCupo"], datos.fechaInicio, datos.fechaFin):
                raise ConflictoError("Uno de los servicios no tiene disponibilidad para las fechas solicitadas")
            tarifa, proveedor = oferta
            servicios.append({
                "tipoServicio": tipo,
                "proveedorId": proveedor["proveedorId"],
                "proveedor": proveedor["razonSocial"],
                "tarifaNetaAdulto": tarifa["tarifaNetaAdulto"],
                "tarifaNetaMenor": tarifa["tarifaNetaMenor"],
                # RN-22: porcentaje de comisión del proveedor (0 para aerolíneas).
                "porcentajeComision": Cotizacion.porcentaje_comision(proveedor),
            })
        # RN-06, RN-22, RN-23: valor por pasajero, total y comisión (ver Cotizacion.calcular).
        calculo = Cotizacion.calcular(datos.pasajeros, servicios)
        cotizacion = {
            "cotizacionId": self._cotizaciones.siguiente_cotizacion_id(),
            "clienteId": cliente_id,
            "destino": ofertas[0][0]["destino"],
            "fechaInicio": datos.fechaInicio.isoformat(),
            "fechaFin": datos.fechaFin.isoformat(),
            "pasajeros": calculo["pasajeros"],
            "tipoAcomodacion": datos.tipoAcomodacion.strip() if datos.tipoAcomodacion else None,
            "detalle": calculo["detalle"],
            "cantidadPasajeros": len(datos.pasajeros),
            "valorPorPasajero": calculo["valorPorPasajero"],
            "totalCotizacion": calculo["totalCotizacion"],
            "comisionTotal": calculo["comisionTotal"],
            # RN-28: vigenteHasta = el mismo día de la emisión a las 23:59:59.
            "fechaEmision": ahora.isoformat(),
            "vigenteHasta": ahora.replace(hour=23, minute=59, second=59).isoformat(),
            # RN-26: la cotización nace emitida, a la espera de la respuesta del cliente (HU-010).
            "estado": "emitida",
            "respuesta": None,
            "motivo": None,
        }
        self._cotizaciones.guardar(cotizacion)
        return Cotizacion.presentar(cotizacion)


class ConsultarCotizacionService:
    """Caso de uso de la consulta de una cotización por el cliente."""

    # Recibe el repositorio de cotizaciones.
    def __init__(self, cotizaciones: CotizacionRepository):
        self._cotizaciones = cotizaciones

    # HU-009: recibe el clienteId del token y el cotizacionId; devuelve la cotización con su estado actual.
    def consultar(self, cliente_id: str, cotizacion_id: str) -> dict:
        """HU-009: devuelve la cotización del cliente con su estado actual (RN-28)."""
        cotizacion = self._cotizaciones.buscar_por_id(cotizacion_id)
        # HU-009: cotización inexistente -> 404 "La cotización no existe"
        if cotizacion is None:
            raise NoEncontradoError("La cotización no existe")
        # HU-009: cotización de otro cliente -> 403 "No tiene permisos para realizar esta acción"
        if cotizacion["clienteId"] != cliente_id:
            raise PermisoDenegadoError("No tiene permisos para realizar esta acción")
        # RN-28: si la vigencia pasó, el estado se guarda e informa como vencida (HU-009 Caso 2, COT-00031).
        estado = Cotizacion.estado_actual(cotizacion, datetime.now(ZONA_COLOMBIA))
        if estado != cotizacion["estado"]:
            cotizacion = self._cotizaciones.actualizar_estado(cotizacion_id, estado)
        return Cotizacion.presentar(cotizacion)


class ResponderCotizacionService:
    """Caso de uso de la respuesta del cliente a su cotización."""

    # Recibe el repositorio de cotizaciones.
    def __init__(self, cotizaciones: CotizacionRepository):
        self._cotizaciones = cotizaciones

    # HU-010: recibe el clienteId del token, el cotizacionId y la respuesta; devuelve cotizacionId, respuesta,
    # motivo, estado y fechaRespuesta.
    def responder(self, cliente_id: str, cotizacion_id: str, datos: RespuestaCotizacion) -> dict:
        """HU-010: registra la aceptación o el rechazo de una cotización emitida y vigente (RN-26, RN-28, RN-30)."""
        # RN-30: el dominio valida la respuesta y el motivo del rechazo (400 con el mensaje de la historia).
        Cotizacion.validar_respuesta(datos)
        cotizacion = self._cotizaciones.buscar_por_id(cotizacion_id)
        # HU-010: cotización inexistente -> 404 "La cotización no existe"
        if cotizacion is None:
            raise NoEncontradoError("La cotización no existe")
        # HU-010: cotización de otro cliente -> 403 "No tiene permisos para realizar esta acción"
        if cotizacion["clienteId"] != cliente_id:
            raise PermisoDenegadoError("No tiene permisos para realizar esta acción")
        ahora = datetime.now(ZONA_COLOMBIA).replace(microsecond=0)
        estado = Cotizacion.estado_actual(cotizacion, ahora)
        if estado != cotizacion["estado"]:
            self._cotizaciones.actualizar_estado(cotizacion_id, estado)
        # RN-26, RN-28: vencida -> 400 "La cotización está vencida y no puede responderse";
        # ya respondida -> 400 "La cotización ya fue respondida".
        Cotizacion.validar_respondible(estado)
        respuesta = datos.respuesta.strip().lower()
        # RN-30: el motivo solo se guarda cuando la cotización se rechaza.
        motivo = datos.motivo.strip() if respuesta == "rechazada" else None
        respondida = self._cotizaciones.registrar_respuesta(cotizacion_id, respuesta, motivo, ahora.isoformat())
        return {
            "cotizacionId": respondida["cotizacionId"],
            "respuesta": respondida["respuesta"],
            "motivo": respondida["motivo"],
            "estado": respondida["estado"],
            "fechaRespuesta": respondida["fechaRespuesta"],
        }

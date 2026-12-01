# Capa: service.
# Qué hace: registra las consultas posventa del cliente y las respuestas del asesor.
# Historias: HU-018 Registrar una consulta posventa; HU-019 Responder y cerrar una consulta posventa.
"""Servicio de posventa: registra las consultas de los clientes sobre sus órdenes."""
from datetime import datetime, timedelta, timezone

from domain.consulta import Consulta, ConsultaCreate, RespuestaConsultaUpdate
from domain.errores import NoEncontradoError, PermisoDenegadoError
from repository.consulta_repository import ConsultaRepository
from repository.venta_repository import VentaRepository

# Zona horaria de Colombia (UTC-5) para fechaRegistro y fechaRespuesta.
ZONA_COLOMBIA = timezone(timedelta(hours=-5))


class RegistrarConsultaService:
    """Caso de uso del registro de una consulta posventa."""

    # Recibe los repositorios de ventas y consultas.
    def __init__(self, ventas: VentaRepository, consultas: ConsultaRepository):
        self._ventas = ventas
        self._consultas = consultas

    # HU-018: recibe el clienteId del token y la solicitud; devuelve la consulta registrada.
    def registrar(self, cliente_id: str, datos: ConsultaCreate) -> dict:
        """HU-018: consulta abierta vinculada a una orden del cliente (RN-83, RN-85); no modifica la venta (RN-81)."""
        # HU-018: el dominio valida los campos y la categoría (400 con el mensaje de la historia).
        Consulta.validar_solicitud(datos)
        venta = self._ventas.buscar_por_id(datos.ventaId.strip())
        # RN-83 / HU-018 Caso 2: orden inexistente -> 404 "La orden de venta no existe"
        if venta is None:
            raise NoEncontradoError("La orden de venta no existe")
        # HU-018: orden de otro cliente -> 403 "No tiene permisos para realizar esta acción"
        if venta["clienteId"] != cliente_id:
            raise PermisoDenegadoError("No tiene permisos para realizar esta acción")
        fecha = datetime.now(ZONA_COLOMBIA).replace(microsecond=0).isoformat()
        # RN-85: consulta abierta sin fecha de vencimiento. RN-81: la venta no se modifica.
        consulta = Consulta.nueva(self._consultas.siguiente_consulta_id(), datos, fecha)
        return Consulta.presentar(self._consultas.guardar(consulta))


class ResponderConsultaService:
    """Caso de uso de la respuesta del asesor a una consulta posventa."""

    # Recibe el repositorio de consultas (la misma instancia que usa HU-018).
    def __init__(self, consultas: ConsultaRepository):
        self._consultas = consultas

    # HU-019: recibe el consultaId y la respuesta; devuelve la consulta respondida.
    def responder(self, consulta_id: str, datos: RespuestaConsultaUpdate) -> dict:
        """HU-019: registra la respuesta y cierra la consulta si se indica; no modifica la venta (RN-81)."""
        # HU-019: respuesta, asesor y cerrar obligatorios (400 con el mensaje de la historia).
        Consulta.validar_respuesta(datos)
        consulta = self._consultas.buscar_por_id(consulta_id)
        # HU-019: consulta inexistente -> 404 "La consulta no existe"
        if consulta is None:
            raise NoEncontradoError("La consulta no existe")
        # HU-019 Caso 4: consulta cerrada -> 400 "La consulta ya está cerrada"
        Consulta.validar_respondible(consulta)
        fecha = datetime.now(ZONA_COLOMBIA).replace(microsecond=0).isoformat()
        # Guarda estado, respuesta, asesor y fechaRespuesta. RN-81: no se modifica la venta.
        return Consulta.presentar_respuesta(self._consultas.actualizar(consulta_id, Consulta.respuesta(datos, fecha)))

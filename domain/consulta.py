# Capa: domain.
# Qué hace: esquemas y reglas de la consulta posventa: registro, respuesta del asesor y cierre.
# Historias: HU-018 Registrar una consulta posventa; HU-019 Responder y cerrar una consulta posventa.
"""Dominio de posventa: reglas del registro de una consulta del cliente."""
from typing import Optional

from pydantic import BaseModel, ConfigDict

from domain.errores import ErrorNegocio

# HU-018: categorías permitidas; ninguna implica cambios en la venta (RN-81).
CATEGORIAS_CONSULTA = ("equipaje", "documentos", "itinerario", "check_in", "servicios_adicionales", "otro")


# HU-018: cuerpo JSON del registro de la consulta.
class ConsultaCreate(BaseModel):
    """Solicitud del cliente para registrar una consulta posventa sobre su orden."""

    ventaId: Optional[str] = None
    categoria: Optional[str] = None
    descripcion: Optional[str] = None

    model_config = ConfigDict(json_schema_extra={"example": {
        "ventaId": "VEN-00010",
        "categoria": "equipaje",
        "descripcion": "¿Puedo llevar una maleta adicional de 23 kg en el vuelo de regreso?",
    }})


# HU-019: cuerpo JSON de la respuesta del asesor.
class RespuestaConsultaUpdate(BaseModel):
    """Respuesta del asesor a una consulta posventa; con cerrar = true la consulta queda cerrada."""

    respuesta: Optional[str] = None
    asesor: Optional[str] = None
    cerrar: Optional[bool] = None

    model_config = ConfigDict(json_schema_extra={"example": {
        "respuesta": "Su tarifa incluye una maleta de 23 kg y un equipaje de mano.",
        "asesor": "Tanner Cedeño",
        "cerrar": True,
    }})


# HU-019: estados en los que la consulta todavía se puede responder.
ESTADOS_RESPONDIBLES = ("abierta", "en_atencion")


# Recibe un texto; devuelve True si es None o solo tiene espacios.
def _vacio(valor: Optional[str]) -> bool:
    return valor is None or not str(valor).strip()


class Consulta:
    """Reglas de negocio de la consulta posventa."""

    # HU-018: valida la solicitud. Recibe ConsultaCreate; lanza ErrorNegocio (400) si no es válida.
    @staticmethod
    def validar_solicitud(datos: ConsultaCreate) -> None:
        """Valida los campos; solo se aceptan las categorías permitidas, que no modifican la venta (RN-81)."""
        # HU-018: orden vacía -> 400 "El identificador de la orden es obligatorio"
        if _vacio(datos.ventaId):
            raise ErrorNegocio("El identificador de la orden es obligatorio")
        # HU-018: categoría vacía -> 400 "La categoría es obligatoria"
        if _vacio(datos.categoria):
            raise ErrorNegocio("La categoría es obligatoria")
        # RN-81 / HU-018 Caso 4: categoría no permitida (por ejemplo cambio_fecha) -> 400 "La categoría de la consulta no es válida"
        if datos.categoria.strip().lower() not in CATEGORIAS_CONSULTA:
            raise ErrorNegocio("La categoría de la consulta no es válida")
        # HU-018 Caso 4: descripción vacía -> 400 "La descripción es obligatoria"
        if _vacio(datos.descripcion):
            raise ErrorNegocio("La descripción es obligatoria")

    # HU-018: recibe el identificador nuevo, la solicitud y la fecha; devuelve la consulta que se guarda.
    @staticmethod
    def nueva(consulta_id: str, datos: ConsultaCreate, fecha: str) -> dict:
        """RN-83: la consulta queda vinculada a la orden; RN-85: queda abierta y sin fecha de vencimiento.
        La respuesta, el asesor y la fecha de respuesta quedan vacíos hasta que el asesor responda (HU-019)."""
        # RN-83: vinculada a la orden; RN-85: estado abierta y sin fecha de vencimiento;
        # respuesta, asesor y fechaRespuesta vacíos para HU-019.
        return {
            "consultaId": consulta_id,
            "ventaId": datos.ventaId.strip(),
            "categoria": datos.categoria.strip().lower(),
            "descripcion": datos.descripcion.strip(),
            "estado": "abierta",
            "respuesta": None,
            "asesor": None,
            "fechaRegistro": fecha,
            "fechaRespuesta": None,
        }

    # HU-019: valida la respuesta. Recibe RespuestaConsultaUpdate; lanza ErrorNegocio (400) si no es válida.
    @staticmethod
    def validar_respuesta(datos: RespuestaConsultaUpdate) -> None:
        """La respuesta y el asesor son obligatorios; cerrar indica si la consulta queda resuelta."""
        # HU-019 Caso 4: respuesta vacía -> 400 "La respuesta es obligatoria"
        if _vacio(datos.respuesta):
            raise ErrorNegocio("La respuesta es obligatoria")
        # HU-019: asesor vacío -> 400 "El asesor es obligatorio"
        if _vacio(datos.asesor):
            raise ErrorNegocio("El asesor es obligatorio")
        # HU-019: cerrar no enviado -> 400 "El indicador cerrar es obligatorio"
        if datos.cerrar is None:
            raise ErrorNegocio("El indicador cerrar es obligatorio")

    # HU-019: recibe la consulta guardada; lanza ErrorNegocio (400) si ya está cerrada.
    @staticmethod
    def validar_respondible(consulta: dict) -> None:
        """Solo se responde una consulta abierta o en atención."""
        # HU-019 Caso 4: consulta cerrada -> 400 "La consulta ya está cerrada"
        if consulta["estado"] not in ESTADOS_RESPONDIBLES:
            raise ErrorNegocio("La consulta ya está cerrada")

    # HU-019: recibe la respuesta y la fecha; devuelve los cambios que se guardan en la consulta.
    @staticmethod
    def respuesta(datos: RespuestaConsultaUpdate, fecha: str) -> dict:
        """Cambios de la consulta: con cerrar queda cerrada; si no, en atención. No modifica la venta (RN-81)."""
        return {
            # HU-019: cerrar = true -> "cerrada"; cerrar = false -> "en_atencion". RN-81: no se toca la venta.
            "estado": "cerrada" if datos.cerrar else "en_atencion",
            "respuesta": datos.respuesta.strip(),
            "asesor": datos.asesor.strip(),
            "fechaRespuesta": fecha,
        }

    # HU-019: recibe la consulta respondida; devuelve consultaId, estado, respuesta, asesor y fechaRespuesta.
    @staticmethod
    def presentar_respuesta(consulta: dict) -> dict:
        """Consulta respondida que devuelve la API."""
        return {
            "consultaId": consulta["consultaId"],
            "estado": consulta["estado"],
            "respuesta": consulta["respuesta"],
            "asesor": consulta["asesor"],
            "fechaRespuesta": consulta["fechaRespuesta"],
        }

    # HU-018: recibe la consulta registrada; devuelve consultaId, ventaId, categoria, descripcion, estado y fechaRegistro.
    @staticmethod
    def presentar(consulta: dict) -> dict:
        """Consulta registrada que devuelve la API."""
        return {
            "consultaId": consulta["consultaId"],
            "ventaId": consulta["ventaId"],
            "categoria": consulta["categoria"],
            "descripcion": consulta["descripcion"],
            "estado": consulta["estado"],
            "fechaRegistro": consulta["fechaRegistro"],
        }

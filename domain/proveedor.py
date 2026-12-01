# Capa: domain.
# Qué hace: esquemas de entrada del proveedor y reglas del registro y del cambio de estado.
# Historias: HU-005 Registrar un proveedor con su comisión pactada;
# HU-006 Desactivar o reactivar un proveedor.
"""Dominio de proveedores: esquemas de entrada y reglas de negocio del registro y del cambio de estado."""
from typing import List, Optional

from pydantic import BaseModel, ConfigDict

from domain.errores import ErrorNegocio

# HU-005: tipos de proveedor permitidos.
TIPOS_PROVEEDOR = ("aerolinea", "mayorista", "hotel", "aseguradora", "transporte")
# HU-006: estados posibles del proveedor (RN-13: solo los activos se ofrecen en el catálogo).
ESTADOS_PROVEEDOR = ("activo", "inactivo")


# HU-005: cuerpo JSON del registro del proveedor.
class ProveedorCreate(BaseModel):
    """Datos que envía la administradora para registrar un proveedor. El dominio valida los obligatorios."""

    nit: Optional[str] = None
    razonSocial: Optional[str] = None
    tipoProveedor: Optional[str] = None
    porcentajeComision: Optional[float] = None
    servicios: Optional[List[str]] = None
    destinos: Optional[List[str]] = None

    model_config = ConfigDict(json_schema_extra={"example": {
        "nit": "900123456-7",
        "razonSocial": "Caribe Travel Mayorista S.A.S.",
        "tipoProveedor": "mayorista",
        "porcentajeComision": 12,
        "servicios": ["hospedaje", "traslado"],
        "destinos": ["Cancún", "Ciudad de México"],
    }})


# HU-006: cuerpo JSON del cambio de estado.
class CambioEstadoProveedor(BaseModel):
    """Nuevo estado del proveedor y motivo del cambio. El dominio valida los obligatorios."""

    estado: Optional[str] = None
    motivo: Optional[str] = None

    model_config = ConfigDict(json_schema_extra={"example": {
        "estado": "inactivo",
        "motivo": "Fin del convenio comercial",
    }})


# Recibe un texto; devuelve True si es None o solo tiene espacios.
def _vacio(valor: Optional[str]) -> bool:
    return valor is None or not str(valor).strip()


# Recibe una lista de textos; devuelve la lista sin vacíos y sin espacios sobrantes.
def _limpiar_lista(valores: Optional[List[str]]) -> List[str]:
    return [v.strip() for v in (valores or []) if not _vacio(v)]


class Proveedor:
    """Reglas de negocio del proveedor."""

    # HU-005: valida el registro. Recibe ProveedorCreate; no devuelve nada si es válido, o lanza ErrorNegocio (400).
    @staticmethod
    def validar_registro(datos: ProveedorCreate) -> None:
        """Valida los obligatorios, el tipo y la comisión pactada (RN-22)."""
        # HU-005: NIT vacío -> 400 "El NIT es obligatorio"
        if _vacio(datos.nit):
            raise ErrorNegocio("El NIT es obligatorio")
        # HU-005: razón social vacía -> 400 "La razón social es obligatoria"
        if _vacio(datos.razonSocial):
            raise ErrorNegocio("La razón social es obligatoria")
        # HU-005: tipo vacío -> 400 "El tipo de proveedor es obligatorio"
        if _vacio(datos.tipoProveedor):
            raise ErrorNegocio("El tipo de proveedor es obligatorio")
        tipo = datos.tipoProveedor.strip().lower()
        # HU-005: tipo no permitido -> 400 "El tipo de proveedor debe ser aerolinea, mayorista, hotel, aseguradora o transporte"
        if tipo not in TIPOS_PROVEEDOR:
            raise ErrorNegocio("El tipo de proveedor debe ser aerolinea, mayorista, hotel, aseguradora o transporte")
        # RN-22: comisión no enviada -> 400 "La comisión pactada es obligatoria"
        if datos.porcentajeComision is None:
            raise ErrorNegocio("La comisión pactada es obligatoria")
        # RN-22: 0 <= comisión <= 100; si no -> 400 "La comisión debe estar entre 0 y 100"
        if not 0 <= datos.porcentajeComision <= 100:
            raise ErrorNegocio("La comisión debe estar entre 0 y 100")
        # RN-22: las aerolíneas no tienen comisión -> 400 "Las aerolíneas se registran con comisión 0"
        if tipo == "aerolinea" and datos.porcentajeComision != 0:
            raise ErrorNegocio("Las aerolíneas se registran con comisión 0")
        # HU-005: sin servicios -> 400 "Debe informar al menos un servicio"
        if not _limpiar_lista(datos.servicios):
            raise ErrorNegocio("Debe informar al menos un servicio")
        # HU-005: sin destinos -> 400 "Debe informar al menos un destino"
        if not _limpiar_lista(datos.destinos):
            raise ErrorNegocio("Debe informar al menos un destino")

    # HU-005: recibe la solicitud; devuelve la lista de servicios limpia.
    @staticmethod
    def servicios(datos: ProveedorCreate) -> List[str]:
        return _limpiar_lista(datos.servicios)

    # HU-005: recibe la solicitud; devuelve la lista de destinos limpia.
    @staticmethod
    def destinos(datos: ProveedorCreate) -> List[str]:
        return _limpiar_lista(datos.destinos)

    # HU-006: valida el cambio de estado. Recibe CambioEstadoProveedor; lanza ErrorNegocio (400) si no es válido.
    @staticmethod
    def validar_cambio_estado(datos: CambioEstadoProveedor) -> None:
        """Valida que el estado sea activo o inactivo y que el motivo esté informado."""
        # HU-006: estado vacío -> 400 "El estado es obligatorio"
        if _vacio(datos.estado):
            raise ErrorNegocio("El estado es obligatorio")
        # HU-006: estado no permitido -> 400 "El estado debe ser activo o inactivo"
        if datos.estado.strip().lower() not in ESTADOS_PROVEEDOR:
            raise ErrorNegocio("El estado debe ser activo o inactivo")
        # HU-006: motivo vacío -> 400 "El motivo es obligatorio"
        if _vacio(datos.motivo):
            raise ErrorNegocio("El motivo es obligatorio")

    # HU-006: recibe el estado actual y la solicitud; lanza ErrorNegocio si el estado no cambia.
    @staticmethod
    def validar_estado_distinto(estado_actual: str, datos: CambioEstadoProveedor) -> None:
        """El nuevo estado debe ser distinto del actual."""
        # HU-006: mismo estado -> 400 "El proveedor ya se encuentra en ese estado"
        if datos.estado.strip().lower() == estado_actual:
            raise ErrorNegocio("El proveedor ya se encuentra en ese estado")

# Capa: service.
# Qué hace: casos de uso del proveedor: registro con su comisión pactada y cambio de estado.
# Historias: HU-005 Registrar un proveedor con su comisión pactada; HU-006 Desactivar o reactivar un proveedor.
"""Servicio de proveedores: orquesta el registro y el cambio de estado aplicando las reglas del dominio."""
from datetime import datetime, timedelta, timezone

from domain.errores import ConflictoError, NoEncontradoError
from domain.proveedor import CambioEstadoProveedor, Proveedor, ProveedorCreate
from repository.proveedor_repository import ProveedorRepository

# Zona horaria de Colombia (UTC-5) para las fechas de registro y de cambio de estado.
ZONA_COLOMBIA = timezone(timedelta(hours=-5))


# HU-005: recibe la comisión; devuelve 12 en lugar de 12.0 cuando no tiene decimales.
def _numero(valor: float):
    """Devuelve la comisión como entero cuando no tiene decimales (12 en lugar de 12.0)."""
    return int(valor) if float(valor).is_integer() else valor


class RegistrarProveedorService:
    """Caso de uso del registro de proveedores."""

    # Recibe el repositorio de proveedores.
    def __init__(self, repositorio: ProveedorRepository):
        self._repositorio = repositorio

    # HU-005: recibe ProveedorCreate; devuelve el proveedor registrado.
    def registrar(self, datos: ProveedorCreate) -> dict:
        """HU-005: registra el proveedor activo con su comisión pactada (RN-13, RN-22)."""
        # RN-22: el dominio valida los campos y la comisión (400 con el mensaje de la historia).
        Proveedor.validar_registro(datos)
        nit = datos.nit.strip()
        existente = self._repositorio.buscar_por_nit(nit)
        # HU-005 Caso 2: NIT ya registrado -> 409 "El proveedor ya se encuentra registrado" con el proveedorId en data.
        if existente:
            raise ConflictoError(
                "El proveedor ya se encuentra registrado",
                {"proveedorId": existente["proveedorId"], "nit": existente["nit"]},
            )
        proveedor = {
            "proveedorId": self._repositorio.siguiente_proveedor_id(),
            "nit": nit,
            "razonSocial": datos.razonSocial.strip(),
            "tipoProveedor": datos.tipoProveedor.strip().lower(),
            "porcentajeComision": _numero(datos.porcentajeComision),
            "servicios": Proveedor.servicios(datos),
            "destinos": Proveedor.destinos(datos),
            # RN-13: el proveedor nuevo queda activo, así que se ofrece en el catálogo.
            "estado": "activo",
            "fechaRegistro": datetime.now(ZONA_COLOMBIA).replace(microsecond=0).isoformat(),
        }
        return dict(self._repositorio.guardar(proveedor))


class CambiarEstadoProveedorService:
    """Caso de uso de la desactivación o reactivación de proveedores."""

    # Recibe el repositorio de proveedores.
    def __init__(self, repositorio: ProveedorRepository):
        self._repositorio = repositorio

    # HU-006: recibe el proveedorId y el cambio; devuelve proveedorId, razonSocial, estado, motivo y fechaCambioEstado.
    def cambiar_estado(self, proveedor_id: str, datos: CambioEstadoProveedor) -> dict:
        """HU-006: cambia el estado del proveedor entre activo e inactivo, sin eliminarlo (RN-13)."""
        # HU-006: el dominio valida estado y motivo (400 con el mensaje de la historia).
        Proveedor.validar_cambio_estado(datos)
        proveedor = self._repositorio.buscar_por_id(proveedor_id)
        # HU-006: proveedor inexistente -> 404 "El proveedor no se encuentra registrado"
        if proveedor is None:
            raise NoEncontradoError("El proveedor no se encuentra registrado")
        # HU-006: mismo estado -> 400 "El proveedor ya se encuentra en ese estado"
        Proveedor.validar_estado_distinto(proveedor["estado"], datos)
        # RN-13: el proveedor no se elimina; solo cambia de estado (inactivo = no se ofrece en el catálogo).
        actualizado = self._repositorio.cambiar_estado(
            proveedor_id,
            datos.estado.strip().lower(),
            datos.motivo.strip(),
            datetime.now(ZONA_COLOMBIA).replace(microsecond=0).isoformat(),
        )
        return {
            "proveedorId": actualizado["proveedorId"],
            "razonSocial": actualizado["razonSocial"],
            "estado": actualizado["estado"],
            "motivo": actualizado["motivo"],
            "fechaCambioEstado": actualizado["fechaCambioEstado"],
        }

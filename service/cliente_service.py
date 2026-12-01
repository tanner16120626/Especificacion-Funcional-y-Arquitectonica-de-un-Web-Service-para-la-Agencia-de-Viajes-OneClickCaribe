# Capa: service.
# Qué hace: casos de uso del cliente: registro, consulta del perfil y actualización del contacto.
# Historias: HU-001 Registrarme en el portal; HU-003 Consultar mi perfil;
# HU-004 Actualizar mis datos de contacto.
"""Servicio de clientes: orquesta el registro, la consulta y la actualización aplicando las reglas del dominio."""
from datetime import datetime, timedelta, timezone

from domain.cliente import (
    VERSION_POLITICA_DATOS,
    Cliente,
    ClienteCreate,
    ClientePerfil,
    ClienteResponse,
    ContactoUpdate,
)
from domain.errores import ConflictoError, NoEncontradoError
from repository.cliente_repository import ClienteRepository
from service.seguridad_service import cifrar_contrasena

# Zona horaria de Colombia (UTC-5) para las fechas de registro y actualización.
ZONA_COLOMBIA = timezone(timedelta(hours=-5))


class ClienteService:
    """Casos de uso del cliente."""

    # Recibe el repositorio de clientes.
    def __init__(self, repositorio: ClienteRepository):
        self._repositorio = repositorio

    # HU-001: recibe ClienteCreate; devuelve el cliente registrado (sin contraseña).
    def registrar(self, datos: ClienteCreate) -> dict:
        """HU-001: registra al cliente con su contraseña cifrada y su autorización de datos."""
        # RN-01, RN-04: el dominio valida los campos y responde 400 con el mensaje de la historia.
        Cliente.validar_registro(datos)
        documento = datos.documento.strip()
        existente = self._repositorio.buscar_por_documento(documento)
        # RN-05: documento ya registrado -> 409 "El cliente ya se encuentra registrado" con el clienteId existente en data.
        if existente:
            raise ConflictoError(
                "El cliente ya se encuentra registrado",
                {"clienteId": existente["clienteId"], "documento": existente["documento"]},
            )
        ahora = datetime.now(ZONA_COLOMBIA).replace(microsecond=0).isoformat()
        cliente = {
            "clienteId": self._repositorio.siguiente_cliente_id(),
            "documento": documento,
            "nombre": datos.nombre.strip(),
            "telefono": datos.telefono.strip() if datos.telefono else None,
            "correo": datos.correo.strip().lower() if datos.correo else None,
            "nacionalidad": datos.nacionalidad.strip().upper(),
            "tipoCliente": datos.tipoCliente.strip().lower(),
            "autorizacionDatos": {
                "aceptada": True,
                "versionPolitica": VERSION_POLITICA_DATOS,
                "fechaAutorizacion": ahora,
            },
            "fechaRegistro": ahora,
        }
        # La cuenta de acceso del cliente nace con rol cliente y la contraseña cifrada.
        cuenta = {
            "cuentaId": self._repositorio.siguiente_cuenta_id(),
            "correo": cliente["correo"],
            "rol": "cliente",
            "clienteId": cliente["clienteId"],
            "contrasenaCifrada": cifrar_contrasena(datos.contrasena),
        }
        self._repositorio.guardar(cliente, cuenta)
        return ClienteResponse(**cliente).model_dump()


class ConsultarClienteService:
    """Caso de uso de la consulta del perfil del cliente."""

    # Recibe el repositorio de clientes.
    def __init__(self, repositorio: ClienteRepository):
        self._repositorio = repositorio

    # HU-003: recibe el clienteId del token; devuelve el perfil sin contraseña.
    def consultar(self, cliente_id: str) -> dict:
        """HU-003: devuelve los datos registrados del cliente identificado por el token, sin la contraseña."""
        cliente = self._repositorio.buscar_por_id(cliente_id)
        # HU-003: cliente del token no encontrado -> 404 "El cliente no se encuentra registrado"
        if cliente is None:
            raise NoEncontradoError("El cliente no se encuentra registrado")
        return ClientePerfil(**cliente).model_dump()


class ActualizarContactoService:
    """Caso de uso de la actualización de los datos de contacto del cliente."""

    # Recibe el repositorio de clientes.
    def __init__(self, repositorio: ClienteRepository):
        self._repositorio = repositorio

    # HU-004: recibe el clienteId del token y los datos; devuelve clienteId, telefono, correo y fechaActualizacion.
    def actualizar(self, cliente_id: str, datos: ContactoUpdate) -> dict:
        """HU-004: actualiza el teléfono y el correo del cliente identificado por el token (RN-04)."""
        cliente = self._repositorio.buscar_por_id(cliente_id)
        # HU-004: cliente del token no encontrado -> 404 "El cliente no se encuentra registrado"
        if cliente is None:
            raise NoEncontradoError("El cliente no se encuentra registrado")
        # RN-04: el dominio valida y calcula el contacto que queda (400 con el mensaje de la historia).
        telefono, correo = Cliente.nuevo_contacto(cliente, datos)
        # HU-004 Caso 2: correo de otro cliente -> 409 "El correo ya está registrado por otro cliente"
        if correo is not None and self._repositorio.correo_en_uso_por_otro(correo, cliente_id):
            raise ConflictoError("El correo ya está registrado por otro cliente")
        ahora = datetime.now(ZONA_COLOMBIA).replace(microsecond=0).isoformat()
        actualizado = self._repositorio.actualizar_contacto(cliente_id, telefono, correo, ahora)
        return {
            "clienteId": actualizado["clienteId"],
            "telefono": actualizado["telefono"],
            "correo": actualizado["correo"],
            "fechaActualizacion": actualizado["fechaActualizacion"],
        }

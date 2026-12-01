# Capa: domain.
# Qué hace: esquemas de entrada y salida del cliente y reglas del registro y de la actualización del contacto.
# Historias: HU-001 Registrarme en el portal; HU-003 Consultar mi perfil;
# HU-004 Actualizar mis datos de contacto.
"""Dominio de clientes: esquemas de entrada y salida, y reglas de negocio del registro y del contacto."""
import re
from typing import Optional

from pydantic import BaseModel, ConfigDict

from domain.errores import ErrorNegocio

# HU-001: tipos de cliente permitidos (solo personas naturales, RN-01).
TIPOS_CLIENTE = ("individual", "pareja", "grupo_familiar")
# HU-001: versión de la política de tratamiento de datos que acepta el cliente (Ley 1581 de 2012).
VERSION_POLITICA_DATOS = "1.0"
# HU-001: longitud mínima de la contraseña.
LONGITUD_MINIMA_CONTRASENA = 8


# HU-001: cuerpo JSON del registro. Todos los campos son opcionales en el esquema para que el dominio
# responda 400 con el mensaje exacto de la historia cuando falta alguno.
class ClienteCreate(BaseModel):
    """Datos que envía el cliente para registrarse en el portal."""

    documento: Optional[str] = None
    nombre: Optional[str] = None
    telefono: Optional[str] = None
    correo: Optional[str] = None
    nacionalidad: Optional[str] = None
    tipoCliente: Optional[str] = None
    contrasena: Optional[str] = None
    aceptaTratamientoDatos: Optional[bool] = None

    model_config = ConfigDict(json_schema_extra={"example": {
        "documento": "1098765432",
        "nombre": "María Fernanda Rojas Díaz",
        "telefono": "+573001234567",
        "correo": "mfrojas@correo.com",
        "nacionalidad": "CO",
        "tipoCliente": "pareja",
        "contrasena": "Cliente2026*",
        "aceptaTratamientoDatos": True,
    }})


# HU-001: autorización del tratamiento de datos que se guarda con el cliente.
class AutorizacionDatos(BaseModel):
    """Registro de la autorización del tratamiento de datos personales (Ley 1581 de 2012)."""

    aceptada: bool
    versionPolitica: str
    fechaAutorizacion: str


# HU-001: respuesta del registro (sin la contraseña).
class ClienteResponse(BaseModel):
    """Datos del cliente que devuelve la API. Nunca incluye la contraseña."""

    clienteId: str
    documento: str
    nombre: str
    telefono: Optional[str] = None
    correo: Optional[str] = None
    nacionalidad: str
    tipoCliente: str
    autorizacionDatos: AutorizacionDatos
    fechaRegistro: str


# HU-003: respuesta del perfil (sin contraseña ni autorización de datos).
class ClientePerfil(BaseModel):
    """Perfil del cliente autenticado. No incluye la contraseña ni la autorización de datos."""

    clienteId: str
    documento: str
    nombre: str
    telefono: Optional[str] = None
    correo: Optional[str] = None
    nacionalidad: str
    tipoCliente: str
    fechaRegistro: str


# HU-004: cuerpo JSON de la actualización; solo cambian los campos enviados.
class ContactoUpdate(BaseModel):
    """Datos de contacto que el cliente puede actualizar. Un campo que no se envía no cambia."""

    telefono: Optional[str] = None
    correo: Optional[str] = None

    model_config = ConfigDict(json_schema_extra={"example": {"telefono": "+573109876543"}})


# HU-004: patrón básico de correo: texto@dominio.extensión.
PATRON_CORREO = r"[^@\s]+@[^@\s]+\.[^@\s]+"


# Recibe un texto; devuelve True si es None o solo tiene espacios.
def _vacio(valor: Optional[str]) -> bool:
    return valor is None or not str(valor).strip()


class Cliente:
    """Reglas de negocio del cliente."""

    # HU-001: valida el registro. Recibe ClienteCreate; no devuelve nada si es válido, o lanza ErrorNegocio (400).
    @staticmethod
    def validar_registro(datos: ClienteCreate) -> None:
        """Aplica las reglas RN-01 y RN-04, la contraseña y la autorización de datos."""
        # HU-001: documento vacío -> 400 "El documento es obligatorio"
        if _vacio(datos.documento):
            raise ErrorNegocio("El documento es obligatorio")
        # HU-001: nombre vacío -> 400 "El nombre es obligatorio"
        if _vacio(datos.nombre):
            raise ErrorNegocio("El nombre es obligatorio")
        # RN-04: nacionalidad vacía -> 400 "La nacionalidad del cliente es obligatoria"
        if _vacio(datos.nacionalidad):
            raise ErrorNegocio("La nacionalidad del cliente es obligatoria")
        # RN-04: la nacionalidad es un código ISO de 2 letras -> 400 "La nacionalidad debe ser un código ISO de 2 letras"
        if not re.fullmatch(r"[A-Za-z]{2}", datos.nacionalidad.strip()):
            raise ErrorNegocio("La nacionalidad debe ser un código ISO de 2 letras")
        # RN-04: sin teléfono ni correo -> 400 "Debe informar al menos un dato de contacto: teléfono o correo"
        if _vacio(datos.telefono) and _vacio(datos.correo):
            raise ErrorNegocio("Debe informar al menos un dato de contacto: teléfono o correo")
        # HU-001: tipo de cliente vacío -> 400 "El tipo de cliente es obligatorio"
        if _vacio(datos.tipoCliente):
            raise ErrorNegocio("El tipo de cliente es obligatorio")
        tipo = datos.tipoCliente.strip().lower()
        # RN-01: solo personas naturales; corporativo -> 400 "Solo se registran clientes persona natural"
        if tipo == "corporativo":
            raise ErrorNegocio("Solo se registran clientes persona natural")
        # HU-001: tipo no permitido -> 400 "El tipo de cliente debe ser individual, pareja o grupo_familiar"
        if tipo not in TIPOS_CLIENTE:
            raise ErrorNegocio("El tipo de cliente debe ser individual, pareja o grupo_familiar")
        # HU-001: contraseña vacía o corta -> 400 "La contraseña debe tener mínimo 8 caracteres"
        if _vacio(datos.contrasena) or len(datos.contrasena) < LONGITUD_MINIMA_CONTRASENA:
            raise ErrorNegocio("La contraseña debe tener mínimo 8 caracteres")
        # Ley 1581 de 2012: sin autorización -> 400 "Debe autorizar el tratamiento de sus datos personales"
        if datos.aceptaTratamientoDatos is not True:
            raise ErrorNegocio("Debe autorizar el tratamiento de sus datos personales")

    # HU-004: recibe el cliente actual y los datos enviados; devuelve la tupla (telefono, correo) que queda.
    @staticmethod
    def nuevo_contacto(actual: dict, datos: ContactoUpdate) -> tuple:
        """Valida la actualización (RN-04) y devuelve el teléfono y el correo que quedan.

        Un campo que no se envía conserva su valor; un campo enviado vacío queda vacío.
        """
        enviados = datos.model_fields_set & {"telefono", "correo"}
        # HU-004: no se envió ningún campo -> 400 "Debe enviar el teléfono o el correo a actualizar"
        if not enviados:
            raise ErrorNegocio("Debe enviar el teléfono o el correo a actualizar")
        telefono = actual.get("telefono")
        correo = actual.get("correo")
        if "telefono" in enviados:
            telefono = None if _vacio(datos.telefono) else datos.telefono.strip()
        if "correo" in enviados:
            correo = None if _vacio(datos.correo) else datos.correo.strip().lower()
            # HU-004 Caso 4: correo con formato inválido -> 400 "El correo no tiene un formato válido"
            if correo is not None and not re.fullmatch(PATRON_CORREO, correo):
                raise ErrorNegocio("El correo no tiene un formato válido")
        # RN-04: el cliente conserva al menos un contacto -> 400 "Debe conservar al menos un dato de contacto"
        if telefono is None and correo is None:
            raise ErrorNegocio("Debe conservar al menos un dato de contacto")
        # HU-004: el correo es el usuario de acceso -> 400 "El correo no puede quedar vacío porque es su usuario de acceso"
        if "correo" in enviados and correo is None:
            raise ErrorNegocio("El correo no puede quedar vacío porque es su usuario de acceso")
        return telefono, correo

# Capa: domain.
# Qué hace: define el cuerpo del inicio de sesión y el error de credenciales inválidas.
# Historias: HU-002 Iniciar sesión en el portal.
"""Dominio de autenticación: esquema de entrada del inicio de sesión y su error de negocio."""
from pydantic import BaseModel, ConfigDict

from domain.errores import ErrorNegocio


# HU-002: cuerpo JSON con correo y contraseña. Si falta un campo, el manejador global de main.py
# responde 400 "El campo 'correo' es obligatorio" o "El campo 'contrasena' es obligatorio".
class LoginRequest(BaseModel):
    """Credenciales que envía el usuario para iniciar sesión en el portal."""

    correo: str
    contrasena: str

    model_config = ConfigDict(json_schema_extra={"example": {
        "correo": "mfrojas@correo.com",
        "contrasena": "Cliente2026*",
    }})


# HU-002: correo inexistente o contraseña incorrecta -> HTTP 401 (el mensaje lo pone el servicio).
class CredencialesInvalidasError(ErrorNegocio):
    """El correo no existe o la contraseña no coincide. Se responde con código 401."""

    status_code = 401

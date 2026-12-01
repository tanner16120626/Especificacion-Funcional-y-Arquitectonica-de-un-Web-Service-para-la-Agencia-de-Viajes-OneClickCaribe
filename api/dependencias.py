# Capa: api.
# Qué hace: valida el token de acceso (Authorization: Bearer) y el rol de la cuenta en cada endpoint protegido.
# Historias: HU-003, HU-004 y HU-008 a HU-018 (rol cliente); HU-005 y HU-006 (rol administradora);
# HU-019 (rol asesor). HU-001, HU-002, HU-007 y el webhook de HU-014 no usan token.
"""Dependencias de seguridad para los endpoints que exigen token de acceso."""
from typing import Optional

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from service.seguridad_service import TokenVencidoError, verificar_token

# Lee el encabezado Authorization: Bearer; auto_error=False para responder 401 con el mensaje propio.
esquema_bearer = HTTPBearer(auto_error=False)


# Recibe las credenciales del encabezado; devuelve los datos del token (sub, rol, clienteId).
def obtener_usuario_actual(
    credenciales: Optional[HTTPAuthorizationCredentials] = Depends(esquema_bearer),
) -> dict:
    """Valida el token del encabezado Authorization: Bearer y devuelve sus datos."""
    # Sin encabezado o sin token -> 401 "Token de acceso inválido o ausente"
    if credenciales is None or not credenciales.credentials:
        raise HTTPException(status_code=401, detail="Token de acceso inválido o ausente")
    try:
        # Valida la firma y la vigencia del token (service/seguridad_service.py).
        return verificar_token(credenciales.credentials)
    # Token vencido -> 401 "La sesión expiró. Inicie sesión nuevamente"
    except TokenVencidoError:
        raise HTTPException(status_code=401, detail="La sesión expiró. Inicie sesión nuevamente")
    # Token alterado o mal formado -> 401 "Token de acceso inválido o ausente"
    except ValueError:
        raise HTTPException(status_code=401, detail="Token de acceso inválido o ausente")


# Recibe los roles permitidos (cliente, administradora o asesor); devuelve la dependencia que se usa con
# Depends(requiere_rol("...")) en cada endpoint protegido.
def requiere_rol(*roles: str):
    """Permite el acceso solo a los usuarios autenticados con alguno de los roles indicados."""

    # Recibe el usuario del token; lo devuelve si su rol está permitido.
    def verificar(usuario: dict = Depends(obtener_usuario_actual)) -> dict:
        # Rol no permitido -> 403 "No tiene permisos para realizar esta acción"
        if usuario.get("rol") not in roles:
            raise HTTPException(status_code=403, detail="No tiene permisos para realizar esta acción")
        return usuario

    return verificar

# Capa: api.
# Qué hace: arma la respuesta única de la API con las claves success, data y message, en ese orden.
# Historias: todas (HU-001 a HU-019).
"""Formato único de respuesta de la API: success, data y message."""
from typing import Any

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse


# Recibe data, message, el código HTTP y success; devuelve un JSONResponse con success, data y message.
def respuesta(data: Any = None, message: str = "", status_code: int = 200, success: bool = True) -> JSONResponse:
    """Construye la respuesta JSON con la estructura success, data y message."""
    # Orden fijo de las claves: success, data, message.
    contenido = {"success": success, "data": data, "message": message}
    return JSONResponse(status_code=status_code, content=jsonable_encoder(contenido))


# Recibe el mensaje, el código HTTP y data opcional; devuelve la respuesta con success = false.
def respuesta_error(message: str, status_code: int, data: Any = None) -> JSONResponse:
    """Construye una respuesta de error con success en false."""
    return respuesta(data=data, message=message, status_code=status_code, success=False)

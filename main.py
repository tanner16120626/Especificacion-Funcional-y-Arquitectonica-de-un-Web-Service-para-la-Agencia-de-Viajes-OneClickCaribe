# Capa: api (punto de entrada de la aplicación FastAPI).
# Qué hace: crea la aplicación, registra los routers de todas las capas api, define los manejadores globales
# de errores (todas las respuestas usan success, data y message) y ajusta la documentación de Swagger.
# Historias: todas (HU-001 a HU-019).
"""Punto de entrada de la API REST de One Click Caribe."""
import os

from dotenv import load_dotenv

# Carga el .env (SECRET_KEY, ACCESS_TOKEN_EXPIRE_MINUTES, PASARELA_CLAVE_NOTIFICACIONES...) antes de importar los routers.
load_dotenv()

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_redoc_html
from fastapi.openapi.utils import get_openapi
from starlette.exceptions import HTTPException as StarletteHTTPException

from api import (
    auth_router,
    clientes_router,
    cotizaciones_router,
    facturacion_router,
    pagos_router,
    posventa_router,
    proveedores_router,
    reservas_router,
    ventas_router,
)
from api.respuesta import respuesta, respuesta_error

# Aplicación FastAPI; ReDoc se sirve en /redoc con una versión fija del script.
app = FastAPI(
    title=os.getenv("APP_NAME", "Web Service One Click Caribe"),
    version="1.0.0",
    redoc_url=None,
)

# Mensajes en español para los errores HTTP de rutas inexistentes (404) o métodos no permitidos (405).
MENSAJES_HTTP = {
    "Not Found": "El recurso solicitado no existe",
    "Method Not Allowed": "Método no permitido para este recurso",
}

# Texto en español de cada tipo de error de validación de pydantic; se usa como "El campo '<campo>' <texto>".
MENSAJES_VALIDACION = {
    "missing": "es obligatorio",
    "bool_parsing": "debe ser verdadero o falso (true o false)",
    "bool_type": "debe ser verdadero o falso (true o false)",
    "string_type": "debe ser un texto",
    "int_parsing": "debe ser un número entero",
    "int_type": "debe ser un número entero",
    "float_parsing": "debe ser un número",
    "float_type": "debe ser un número",
    "list_type": "debe ser una lista",
    "dict_type": "debe ser un objeto JSON",
    "model_type": "debe ser un objeto JSON",
    "date_parsing": "debe ser una fecha con formato AAAA-MM-DD",
    "date_from_datetime_parsing": "debe ser una fecha con formato AAAA-MM-DD",
}


# Manejador de HTTPException (por ejemplo 401 y 403 de api/dependencias.py): responde con success, data y message;
# el detail de la excepción pasa a ser el message.
@app.exception_handler(StarletteHTTPException)
async def manejar_error_http(request: Request, error: StarletteHTTPException):
    """Toda excepción HTTP se responde con success, data y message."""
    detalle = error.detail
    # Si el detail trae message y data, se respetan los dos.
    if isinstance(detalle, dict):
        return respuesta_error(detalle.get("message", ""), error.status_code, detalle.get("data"))
    # Si no, el detail es el mensaje (traducido si es "Not Found" o "Method Not Allowed").
    return respuesta_error(MENSAJES_HTTP.get(str(detalle), str(detalle)), error.status_code)


# Manejador de errores de formato del JSON (campos faltantes o tipos inválidos) -> 400 con success, data y message,
# por ejemplo "El campo 'monto' debe ser un número entero" o "El campo 'contrasena' es obligatorio".
@app.exception_handler(RequestValidationError)
async def manejar_error_validacion(request: Request, error: RequestValidationError):
    """Los errores de formato del JSON se responden con código 400 y success, data y message."""
    mensajes = []
    for detalle in error.errors():
        campo = ".".join(str(parte) for parte in detalle.get("loc", ()) if parte not in ("body", "query", "path", "header"))
        tipo = detalle.get("type", "")
        # Cuerpo que no es JSON -> 400 "El cuerpo de la solicitud no es un JSON válido"
        if tipo == "json_invalid":
            mensajes.append("El cuerpo de la solicitud no es un JSON válido")
        # Tipo conocido -> "El campo '<campo>' <texto de MENSAJES_VALIDACION>".
        elif tipo in MENSAJES_VALIDACION:
            mensajes.append(f"El campo '{campo}' {MENSAJES_VALIDACION[tipo]}")
        # Cualquier otro tipo -> "El campo '<campo>' no tiene un valor válido".
        else:
            mensajes.append(f"El campo '{campo}' no tiene un valor válido")
    # Varios errores se unen con "; ".
    mensaje = "; ".join(mensajes) if mensajes else "Los datos enviados no son válidos"
    return respuesta_error(mensaje, 400)


# Manejador de cualquier error no controlado -> 500 "Ocurrió un error interno en el servidor".
@app.exception_handler(Exception)
async def manejar_error_interno(request: Request, error: Exception):
    """Cualquier error no controlado se responde con código 500 y success, data y message."""
    return respuesta_error("Ocurrió un error interno en el servidor", 500)


# GET /health: verifica que el servicio esté disponible (sin token) -> 200 "Servicio disponible".
@app.get("/health", tags=["Sistema"])
def health():
    """Verifica que el servicio esté disponible."""
    return respuesta(
        data={"status": "ok", "version": "1.0.0", "environment": os.getenv("APP_ENV", "development")},
        message="Servicio disponible",
    )


# GET /redoc: documentación ReDoc (no aparece en Swagger).
@app.get("/redoc", include_in_schema=False)
def redoc():
    return get_redoc_html(
        openapi_url=app.openapi_url,
        title=app.title + " - ReDoc",
        redoc_js_url="https://cdn.jsdelivr.net/npm/redoc@2.1.5/bundles/redoc.standalone.js",
    )


# Registra los routers de todas las historias (HU-001 a HU-019).
for modulo in (
    auth_router,
    clientes_router,
    proveedores_router,
    cotizaciones_router,
    ventas_router,
    pagos_router,
    reservas_router,
    facturacion_router,
    posventa_router,
):
    app.include_router(modulo.router)


# Recibe nada; devuelve el esquema OpenAPI ajustado al formato de la API (se calcula una sola vez).
def documentacion_personalizada():
    """Ajusta la documentación de Swagger al formato de la API: sin 422 y con data en los errores."""
    if app.openapi_schema:
        return app.openapi_schema
    esquema = get_openapi(title=app.title, version=app.version, routes=app.routes)
    for ruta in esquema.get("paths", {}).values():
        for operacion in ruta.values():
            respuestas = operacion.get("responses", {})
            # Quita la respuesta 422 de FastAPI: los errores de validación se responden con 400 (ver arriba).
            respuestas.pop("422", None)
            for detalle in respuestas.values():
                ejemplo = detalle.get("content", {}).get("application/json", {}).get("example")
                # Si un ejemplo de error no trae data, se completa con data = null en orden success, data, message.
                if isinstance(ejemplo, dict) and "success" in ejemplo and "data" not in ejemplo:
                    detalle["content"]["application/json"]["example"] = {
                        "success": ejemplo["success"],
                        "data": None,
                        "message": ejemplo.get("message", ""),
                    }
    # Quita de Swagger los esquemas de validación de FastAPI que la API no usa.
    componentes = esquema.get("components", {}).get("schemas", {})
    componentes.pop("HTTPValidationError", None)
    componentes.pop("ValidationError", None)
    app.openapi_schema = esquema
    return esquema


# Swagger usa el esquema ajustado.
app.openapi = documentacion_personalizada

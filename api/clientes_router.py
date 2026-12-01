# Capa: api.
# Qué hace: expone el registro, la consulta del perfil y la actualización del contacto del cliente.
# Historias: HU-001 Registrarme en el portal; HU-003 Consultar mi perfil; HU-004 Actualizar mis datos de contacto.
"""Router de clientes."""
from fastapi import APIRouter, Depends

from api.dependencias import requiere_rol
from api.respuesta import respuesta, respuesta_error
from domain.cliente import ClienteCreate, ContactoUpdate
from domain.errores import ErrorNegocio
from repository.cliente_repository import cliente_repository
from service.cliente_service import ActualizarContactoService, ClienteService, ConsultarClienteService

# Rutas con el prefijo /api/v1, en la etiqueta Clientes de Swagger.
router = APIRouter(prefix="/api/v1", tags=["Clientes"])


# Crea el servicio con las instancias únicas de los repositorios (los datos se comparten en la sesión).
def obtener_cliente_service() -> ClienteService:
    return ClienteService(cliente_repository)


# Crea el servicio con las instancias únicas de los repositorios (los datos se comparten en la sesión).
def obtener_consultar_cliente_service() -> ConsultarClienteService:
    return ConsultarClienteService(cliente_repository)


# Crea el servicio con las instancias únicas de los repositorios (los datos se comparten en la sesión).
def obtener_actualizar_contacto_service() -> ActualizarContactoService:
    return ActualizarContactoService(cliente_repository)


# Recibe la descripción y el JSON de ejemplo; devuelve el bloque de respuesta que muestra Swagger.
def _ejemplo(descripcion: str, contenido: dict) -> dict:
    return {"description": descripcion, "content": {"application/json": {"example": contenido}}}


# HU-001 Registrarme en el portal: POST /api/v1/clientes.
# Seguridad: endpoint público (no exige token).
# Éxito: 201 "Cliente registrado exitosamente".
# Errores de negocio: 400 con el mensaje de la validación (RN-01, RN-04); 409 "El cliente ya se encuentra registrado" (RN-05).
@router.post(
    "/clientes",
    status_code=201,
    summary="HU-001 Registrarme en el portal",
    description="Registra al cliente con sus datos personales, una contraseña cifrada y su autorización "
                "para el tratamiento de datos (Ley 1581 de 2012). Aplica RN-01, RN-04 y RN-05.",
    responses={
        201: _ejemplo("Cliente registrado", {"success": True, "data": {
            "clienteId": "CLI-00188", "documento": "1098765432", "nombre": "María Fernanda Rojas Díaz",
            "telefono": "+573001234567", "correo": "mfrojas@correo.com", "nacionalidad": "CO", "tipoCliente": "pareja",
            "autorizacionDatos": {"aceptada": True, "versionPolitica": "1.0", "fechaAutorizacion": "2026-11-11T10:15:00-05:00"},
            "fechaRegistro": "2026-11-11T10:15:00-05:00"}, "message": "Cliente registrado exitosamente"}),
        400: _ejemplo("Datos inválidos", {"success": False, "data": None, "message": "Debe autorizar el tratamiento de sus datos personales"}),
        409: _ejemplo("Documento ya registrado", {"success": False, "data": {"clienteId": "CLI-00188", "documento": "1098765432"},
                                                  "message": "El cliente ya se encuentra registrado"}),
        500: _ejemplo("Error del repositorio", {"success": False, "data": None, "message": "No fue posible registrar el cliente"}),
    },
)
def registrar_cliente(datos: ClienteCreate, servicio: ClienteService = Depends(obtener_cliente_service)):
    try:
        cliente = servicio.registrar(datos)
        # Respuesta exitosa: 201 "Cliente registrado exitosamente", con success, data y message.
        return respuesta(data=cliente, message="Cliente registrado exitosamente", status_code=201)
    # Error de negocio del servicio o del dominio -> su código HTTP y su mensaje exacto en message.
    except ErrorNegocio as error:
        return respuesta_error(error.mensaje, error.status_code, error.data)
    # Fallo inesperado (por ejemplo del repositorio) -> 500 "No fue posible registrar el cliente"
    except Exception:
        return respuesta_error("No fue posible registrar el cliente", 500)


# HU-003 Consultar mi perfil: GET /api/v1/clientes/me.
# Seguridad: requiere_rol("cliente") (candado de Authorize en Swagger).
# Sin token o con un token alterado -> 401 "Token de acceso inválido o ausente";
# con el token vencido -> 401 "La sesión expiró. Inicie sesión nuevamente".
# Cuenta con otro rol -> 403 "No tiene permisos para realizar esta acción".
# Éxito: 200 "Cliente consultado exitosamente" (el cliente sale del token, nunca de la URL).
# Errores de negocio: 404 "El cliente no se encuentra registrado".
@router.get(
    "/clientes/me",
    status_code=200,
    summary="HU-003 Consultar mi perfil",
    description="Devuelve los datos registrados del cliente autenticado, sin la contraseña. El cliente se identifica "
                "con el token de acceso del encabezado Authorization: Bearer, nunca con la URL. Solo para el rol cliente.",
    responses={
        200: _ejemplo("Cliente consultado", {"success": True, "data": {
            "clienteId": "CLI-00188", "documento": "1098765432", "nombre": "María Fernanda Rojas Díaz",
            "telefono": "+573001234567", "correo": "mfrojas@correo.com", "nacionalidad": "CO", "tipoCliente": "pareja",
            "fechaRegistro": "2026-11-11T10:15:00-05:00"}, "message": "Cliente consultado exitosamente"}),
        401: _ejemplo("Token vencido, inválido o ausente", {"success": False, "data": None, "message": "La sesión expiró. Inicie sesión nuevamente"}),
        403: _ejemplo("La cuenta no tiene rol cliente", {"success": False, "data": None, "message": "No tiene permisos para realizar esta acción"}),
        404: _ejemplo("Cliente no encontrado", {"success": False, "data": None, "message": "El cliente no se encuentra registrado"}),
        500: _ejemplo("Error del repositorio", {"success": False, "data": None, "message": "No fue posible consultar el cliente"}),
    },
)
def consultar_mi_perfil(
    usuario: dict = Depends(requiere_rol("cliente")),
    servicio: ConsultarClienteService = Depends(obtener_consultar_cliente_service),
):
    try:
        cliente = servicio.consultar(usuario.get("clienteId"))
        # Respuesta exitosa: 200 "Cliente consultado exitosamente" (el cliente sale del token, nunca de la URL), con success, data y message.
        return respuesta(data=cliente, message="Cliente consultado exitosamente")
    # Error de negocio del servicio o del dominio -> su código HTTP y su mensaje exacto en message.
    except ErrorNegocio as error:
        return respuesta_error(error.mensaje, error.status_code, error.data)
    # Fallo inesperado (por ejemplo del repositorio) -> 500 "No fue posible consultar el cliente"
    except Exception:
        return respuesta_error("No fue posible consultar el cliente", 500)


# HU-004 Actualizar mis datos de contacto: PATCH /api/v1/clientes/me.
# Seguridad: requiere_rol("cliente") (candado de Authorize en Swagger).
# Sin token o con un token alterado -> 401 "Token de acceso inválido o ausente";
# con el token vencido -> 401 "La sesión expiró. Inicie sesión nuevamente".
# Cuenta con otro rol -> 403 "No tiene permisos para realizar esta acción".
# Éxito: 200 "Datos de contacto actualizados exitosamente".
# Errores de negocio: 400 con el mensaje de la validación (RN-04); 404 "El cliente no se encuentra registrado"; 409 "El correo ya está registrado por otro cliente".
@router.patch(
    "/clientes/me",
    status_code=200,
    summary="HU-004 Actualizar mis datos de contacto",
    description="Actualiza el teléfono y/o el correo del cliente autenticado (Ley 1581 de 2012). Un campo que no se "
                "envía no cambia y uno enviado vacío queda vacío; debe quedar al menos un dato de contacto (RN-04). "
                "El correo no puede quedar vacío porque es el usuario de acceso; si cambia, el inicio de sesión se "
                "realiza con el correo nuevo. Solo para el rol cliente.",
    responses={
        200: _ejemplo("Datos de contacto actualizados", {"success": True, "data": {
            "clienteId": "CLI-00188", "telefono": "+573109876543", "correo": "mfrojas@correo.com",
            "fechaActualizacion": "2026-11-11T10:15:00-05:00"}, "message": "Datos de contacto actualizados exitosamente"}),
        400: _ejemplo("Datos inválidos. Si el correo se envía vacío, el mensaje es \"El correo no puede quedar vacío "
                      "porque es su usuario de acceso\"",
                      {"success": False, "data": None, "message": "El correo no tiene un formato válido"}),
        401: _ejemplo("Token vencido, inválido o ausente", {"success": False, "data": None, "message": "La sesión expiró. Inicie sesión nuevamente"}),
        403: _ejemplo("La cuenta no tiene rol cliente", {"success": False, "data": None, "message": "No tiene permisos para realizar esta acción"}),
        404: _ejemplo("Cliente no encontrado", {"success": False, "data": None, "message": "El cliente no se encuentra registrado"}),
        409: _ejemplo("Correo de otro cliente", {"success": False, "data": None, "message": "El correo ya está registrado por otro cliente"}),
        500: _ejemplo("Error del repositorio", {"success": False, "data": None, "message": "No fue posible actualizar los datos de contacto"}),
    },
)
def actualizar_mis_datos_de_contacto(
    datos: ContactoUpdate,
    usuario: dict = Depends(requiere_rol("cliente")),
    servicio: ActualizarContactoService = Depends(obtener_actualizar_contacto_service),
):
    try:
        contacto = servicio.actualizar(usuario.get("clienteId"), datos)
        # Respuesta exitosa: 200 "Datos de contacto actualizados exitosamente", con success, data y message.
        return respuesta(data=contacto, message="Datos de contacto actualizados exitosamente")
    # Error de negocio del servicio o del dominio -> su código HTTP y su mensaje exacto en message.
    except ErrorNegocio as error:
        return respuesta_error(error.mensaje, error.status_code, error.data)
    # Fallo inesperado (por ejemplo del repositorio) -> 500 "No fue posible actualizar los datos de contacto"
    except Exception:
        return respuesta_error("No fue posible actualizar los datos de contacto", 500)

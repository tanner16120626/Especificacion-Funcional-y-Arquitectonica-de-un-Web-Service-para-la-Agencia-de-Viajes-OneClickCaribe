# Capa: api.
# Qué hace: expone el pago en línea, el webhook de la pasarela y la consulta de pagos y saldo.
# Historias: HU-013 Pagar mi compra en línea; HU-014 Confirmar automáticamente mi pago por PSE;
# HU-015 Consultar mis pagos y mi saldo.
"""Router de Pagos."""
from fastapi import APIRouter, Depends

from api.dependencias import requiere_rol
from api.respuesta import respuesta, respuesta_error
from domain.errores import ErrorNegocio
from domain.pago import NotificacionPagoCreate, PagoCreate
from repository.cliente_repository import cliente_repository
from repository.cotizacion_repository import cotizacion_repository
from repository.factura_repository import factura_repository
from repository.liquidacion_repository import liquidacion_repository
from repository.pago_repository import pago_repository
from repository.reserva_repository import reserva_repository
from repository.tarifa_repository import tarifa_repository
from repository.venta_repository import venta_repository
from service.pago_service import (AplicarPagoAprobadoService, AutomatizarOrdenPagadaService, ConsultarPagosService,
                                  ProcesarNotificacionPagoService, ProcesarPagoService)
from service.pasarela_service import clave_notificaciones, pasarela_pagos

# Rutas con el prefijo /api/v1, en la etiqueta Pagos de Swagger.
router = APIRouter(prefix="/api/v1", tags=["Pagos"])

# HU-013: código HTTP y mensaje según el resultado del servicio.
MENSAJES_PAGO = {
    "aprobado": (201, "Pago aprobado exitosamente"),
    "pendiente": (201, "Pago en proceso. Complete la operación en su banco"),
    "repetido": (200, "El pago ya fue procesado con esta clave de idempotencia"),
}


# HU-013 y HU-014: arma el servicio que aplica un pago aprobado y la automatización de la orden pagada
# (liquidación, reserva y factura) con las instancias únicas de los repositorios.
def _aplicar_pago_aprobado_service() -> AplicarPagoAprobadoService:
    automatizacion = AutomatizarOrdenPagadaService(liquidacion_repository, reserva_repository, factura_repository,
                                                   cotizacion_repository, tarifa_repository, cliente_repository)
    return AplicarPagoAprobadoService(venta_repository, automatizacion)


# Crea el servicio con las instancias únicas de los repositorios (los datos se comparten en la sesión).
def obtener_procesar_pago_service() -> ProcesarPagoService:
    return ProcesarPagoService(venta_repository, pago_repository, reserva_repository, factura_repository,
                               pasarela_pagos, _aplicar_pago_aprobado_service())


# HU-014: crea el servicio con las instancias únicas de los repositorios (los datos se comparten en la sesión). Incluye la clave para validar la firma.
def obtener_procesar_notificacion_pago_service() -> ProcesarNotificacionPagoService:
    return ProcesarNotificacionPagoService(venta_repository, pago_repository, reserva_repository, factura_repository,
                                           _aplicar_pago_aprobado_service(), clave_notificaciones())


# Crea el servicio con las instancias únicas de los repositorios (los datos se comparten en la sesión).
def obtener_consultar_pagos_service() -> ConsultarPagosService:
    return ConsultarPagosService(venta_repository, pago_repository)


# Recibe la descripción y el JSON de ejemplo; devuelve el bloque de respuesta que muestra Swagger.
def _ejemplo(descripcion: str, contenido: dict) -> dict:
    return {"description": descripcion, "content": {"application/json": {"example": contenido}}}


# HU-013: pago de ejemplo de Swagger (abono de 5.000.000 a VEN-00012).
_PAGO_APROBADO = {
    "pagoId": "PAG-00021", "ventaId": "VEN-00012", "transaccionId": "TRX-5580002", "medioPago": "tarjeta_credito",
    "monto": 5000000, "estado": "aprobado", "saldoPendiente": 3081600, "estadoOrden": "pago_parcial",
    "reservaConfirmada": False, "facturaGenerada": False, "fechaPago": "2026-11-11T10:15:00-05:00"}


# HU-013 Pagar mi compra en línea: POST /api/v1/pagos.
# Seguridad: requiere_rol("cliente") (candado de Authorize en Swagger).
# Sin token o con un token alterado -> 401 "Token de acceso inválido o ausente";
# con el token vencido -> 401 "La sesión expiró. Inicie sesión nuevamente".
# Cuenta con otro rol -> 403 "No tiene permisos para realizar esta acción".
# Éxito: 201 "Pago aprobado exitosamente"; PSE -> 201 "Pago en proceso. Complete la operación en su banco"; clave repetida -> 200 "El pago ya fue procesado con esta clave de idempotencia".
# Errores de negocio: 400 (validación y monto); 402 rechazado; 404 orden inexistente; 409 orden pagada o clave usada; 503 pasarela caída.
@router.post(
    "/pagos",
    status_code=201,
    summary="HU-013 Pagar mi compra en línea",
    description="Procesa el pago total o un abono de una orden de venta del cliente autenticado con la pasarela de "
                "pagos simulada. Medios: pse, tarjeta_credito o tarjeta_debito; la tarjeta llega como token de la "
                "pasarela (prefijo tok_) y nunca su número. La orden debe tener saldo (RN-44) y el monto no supera el "
                "saldo disponible (saldo pendiente menos los PSE pendientes). Una claveIdempotencia repetida devuelve "
                "el pago original sin cobrar de nuevo. Pasarela simulada: tarjeta con tok_aprobado (o cualquier otro "
                "token tok_) se aprueba; tok_rechazado responde 402; tok_no_disponible responde 503. PSE con un banco "
                "banco_ (por ejemplo banco_bancolombia) queda pendiente hasta HU-014; banco_no_disponible responde 503. "
                "Con saldo cero la orden queda pagada (RN-45), se liquida a los proveedores al valor neto (RN-48, "
                "RN-49), se confirma la reserva (RN-61, RN-62) y se genera la factura (RN-53, RN-57). Si queda saldo, "
                "la orden pasa a pago_parcial. Solo para el rol cliente.",
    responses={
        200: _ejemplo("claveIdempotencia repetida: se devuelve el pago original sin un nuevo cobro",
                      {"success": True, "data": _PAGO_APROBADO,
                       "message": "El pago ya fue procesado con esta clave de idempotencia"}),
        201: _ejemplo("Pago aprobado (tarjeta). Por PSE el message es \"Pago en proceso. Complete la operación en "
                      "su banco\", el estado es pendiente y data incluye urlPago",
                      {"success": True, "data": _PAGO_APROBADO, "message": "Pago aprobado exitosamente"}),
        400: _ejemplo("Datos inválidos o monto mayor que el saldo",
                      {"success": False, "data": None, "message": "El monto supera el saldo pendiente"}),
        401: _ejemplo("Token vencido, inválido o ausente", {"success": False, "data": None, "message": "Token de acceso inválido o ausente"}),
        402: _ejemplo("La pasarela rechazó la transacción; el pago queda registrado como rechazado y el saldo no cambia",
                      {"success": False, "data": {
                          "pagoId": "PAG-00023", "ventaId": "VEN-00014", "transaccionId": "TRX-5580004",
                          "medioPago": "tarjeta_debito", "monto": 8081600, "estado": "rechazado",
                          "saldoPendiente": 8081600, "estadoOrden": "pendiente_pago", "reservaConfirmada": False,
                          "facturaGenerada": False, "fechaPago": "2026-11-11T10:40:00-05:00"},
                       "message": "La transacción fue rechazada por la entidad financiera"}),
        403: _ejemplo("La orden es de otro cliente o la cuenta no tiene rol cliente",
                      {"success": False, "data": None, "message": "No tiene permisos para realizar esta acción"}),
        404: _ejemplo("Orden no encontrada", {"success": False, "data": None, "message": "La orden de venta no existe"}),
        409: _ejemplo("Orden ya pagada. Si la claveIdempotencia se usó con otra orden, monto o medio, el message es "
                      "\"La clave de idempotencia ya se usó en otro intento de pago\"",
                      {"success": False, "data": None, "message": "La orden ya está pagada y no tiene saldo pendiente"}),
        500: _ejemplo("Error del repositorio", {"success": False, "data": None, "message": "No fue posible procesar el pago"}),
        503: _ejemplo("La pasarela no responde; no se registra el cobro",
                      {"success": False, "data": None, "message": "La pasarela de pagos no está disponible. Intente más tarde"}),
    },
)
def pagar_mi_compra_en_linea(
    datos: PagoCreate,
    usuario: dict = Depends(requiere_rol("cliente")),
    servicio: ProcesarPagoService = Depends(obtener_procesar_pago_service),
):
    try:
        resultado, pago = servicio.procesar(usuario.get("clienteId"), datos)
        # HU-013: aprobado y pendiente -> 201; repetido -> 200 (ver MENSAJES_PAGO).
        codigo, mensaje = MENSAJES_PAGO[resultado]
        # Respuesta exitosa: 201 "Pago aprobado exitosamente"; PSE -> 201 "Pago en proceso. Complete la operación en su banco"; clave repetida -> 200 "El pago ya fue procesado con esta clave de idempotencia", con success, data y message.
        return respuesta(data=pago, message=mensaje, status_code=codigo)
    # Error de negocio del servicio o del dominio -> su código HTTP y su mensaje exacto en message.
    except ErrorNegocio as error:
        return respuesta_error(error.mensaje, error.status_code, error.data)
    # Fallo inesperado (por ejemplo del repositorio) -> 500 "No fue posible procesar el pago"
    except Exception:
        return respuesta_error("No fue posible procesar el pago", 500)


# HU-014: resultado de ejemplo de Swagger (aprobación del PSE que deja pagada VEN-00012).
_NOTIFICACION_APROBADA = {
    "pagoId": "PAG-00022", "transaccionId": "TRX-5580003", "estadoPago": "aprobado", "saldoPendiente": 0,
    "estadoOrden": "pagada", "reservaConfirmada": True, "facturaGenerada": True}


# HU-014 Confirmar automáticamente mi pago por PSE: POST /api/v1/pagos/notificaciones.
# Seguridad: no usa el token del cliente; lo invoca la pasarela y se autentica con la firma HMAC-SHA256.
# Sin firma -> 401 "La firma de la notificación es obligatoria"; firma inválida -> 401
# "La firma de la notificación no es válida".
# Éxito: 200 "Notificación procesada exitosamente"; repetida -> 200 "La notificación ya fue procesada".
# Errores de negocio: 400 (campos, estado o monto distinto); 401 firma; 404 "La transacción no existe".
@router.post(
    "/pagos/notificaciones",
    status_code=200,
    summary="HU-014 Confirmar automáticamente mi pago por PSE",
    description="Webhook que invoca la pasarela de pagos cuando el banco resuelve una transacción PSE pendiente. "
                "No usa el token del cliente: se autentica con la firma de la notificación. La firma es HMAC-SHA256 "
                "en hexadecimal de la cadena \"transaccionId|estado|monto\" (por ejemplo "
                "\"TRX-5580003|aprobado|3081600\"), con la clave compartida PASARELA_CLAVE_NOTIFICACIONES del .env "
                "o, si no está definida, con la clave de prueba \"clave-pasarela-simulada-2026\". El estado es "
                "aprobado o rechazado y el monto debe coincidir con el del pago registrado. Si el pago ya no está "
                "pendiente, la notificación no se aplica de nuevo. Con aprobado se recalcula el saldo (RN-45) y, si "
                "llega a cero, la orden queda pagada, se liquida a los proveedores (RN-48, RN-49), se confirma la "
                "reserva (RN-61, RN-62) y se genera la factura (RN-53, RN-57). Con rechazado el saldo no cambia y "
                "queda libre para otro pago.",
    responses={
        200: _ejemplo("Notificación procesada. Si el pago ya no estaba pendiente, el message es \"La notificación "
                      "ya fue procesada\" y data muestra el pago tal como quedó",
                      {"success": True, "data": _NOTIFICACION_APROBADA, "message": "Notificación procesada exitosamente"}),
        400: _ejemplo("Datos inválidos, estado distinto de aprobado o rechazado, o monto distinto al registrado",
                      {"success": False, "data": None, "message": "El monto no coincide con la transacción"}),
        401: _ejemplo("Firma inválida. Sin firma, el message es \"La firma de la notificación es obligatoria\"",
                      {"success": False, "data": None, "message": "La firma de la notificación no es válida"}),
        404: _ejemplo("Transacción no encontrada", {"success": False, "data": None, "message": "La transacción no existe"}),
        500: _ejemplo("Error del repositorio", {"success": False, "data": None, "message": "No fue posible procesar la notificación"}),
    },
)
def confirmar_automaticamente_mi_pago_por_pse(
    datos: NotificacionPagoCreate,
    servicio: ProcesarNotificacionPagoService = Depends(obtener_procesar_notificacion_pago_service),
):
    try:
        aplicada, resultado = servicio.procesar(datos)
        # HU-014 Caso 2: si el pago ya no estaba pendiente -> "La notificación ya fue procesada".
        mensaje = "Notificación procesada exitosamente" if aplicada else "La notificación ya fue procesada"
        # Respuesta exitosa: 200 "Notificación procesada exitosamente"; repetida -> 200 "La notificación ya fue procesada", con success, data y message.
        return respuesta(data=resultado, message=mensaje)
    # Error de negocio del servicio o del dominio -> su código HTTP y su mensaje exacto en message.
    except ErrorNegocio as error:
        return respuesta_error(error.mensaje, error.status_code, error.data)
    # Fallo inesperado (por ejemplo del repositorio) -> 500 "No fue posible procesar la notificación"
    except Exception:
        return respuesta_error("No fue posible procesar la notificación", 500)


# HU-015 Consultar mis pagos y mi saldo: GET /api/v1/ventas/{ventaId}/pagos.
# Seguridad: requiere_rol("cliente") (candado de Authorize en Swagger).
# Sin token o con un token alterado -> 401 "Token de acceso inválido o ausente";
# con el token vencido -> 401 "La sesión expiró. Inicie sesión nuevamente".
# Cuenta con otro rol -> 403 "No tiene permisos para realizar esta acción".
# Éxito: 200 "Pagos consultados exitosamente"; sin pagos -> 200 "La orden no tiene pagos registrados".
# Errores de negocio: 404 "La orden de venta no existe"; 403 si la orden es de otro cliente.
@router.get(
    "/ventas/{ventaId}/pagos",
    status_code=200,
    summary="HU-015 Consultar mis pagos y mi saldo",
    description="Lista los pagos de una orden del cliente autenticado, en orden de fecha, con pagoId, fechaPago, "
                "medioPago, monto y estado (aprobado, pendiente o rechazado); nunca muestra datosPago ni datos de la "
                "tarjeta. totalAprobado suma solo los pagos aprobados y saldoPendiente es el valor de la orden menos "
                "esos pagos (RN-45); un PSE pendiente aparece en la lista sin descontarse del saldo. Una orden sin "
                "pagos responde con la lista vacía y el mensaje \"La orden no tiene pagos registrados\". Solo para el "
                "rol cliente.",
    responses={
        200: _ejemplo("Pagos consultados. Sin pagos, pagos es una lista vacía y el message es \"La orden no tiene "
                      "pagos registrados\"", {"success": True, "data": {
                          "ventaId": "VEN-00012", "valorTotal": 8081600, "totalAprobado": 5000000,
                          "saldoPendiente": 3081600, "pagos": [
                              {"pagoId": "PAG-00021", "fechaPago": "2026-11-11T10:15:00-05:00",
                               "medioPago": "tarjeta_credito", "monto": 5000000, "estado": "aprobado"},
                              {"pagoId": "PAG-00022", "fechaPago": "2026-11-11T10:20:00-05:00",
                               "medioPago": "pse", "monto": 3081600, "estado": "pendiente"}]},
                       "message": "Pagos consultados exitosamente"}),
        401: _ejemplo("Token vencido, inválido o ausente", {"success": False, "data": None, "message": "Token de acceso inválido o ausente"}),
        403: _ejemplo("La orden es de otro cliente o la cuenta no tiene rol cliente",
                      {"success": False, "data": None, "message": "No tiene permisos para realizar esta acción"}),
        404: _ejemplo("Orden no encontrada", {"success": False, "data": None, "message": "La orden de venta no existe"}),
        500: _ejemplo("Error del repositorio", {"success": False, "data": None, "message": "No fue posible consultar los pagos"}),
    },
)
def consultar_mis_pagos_y_mi_saldo(
    ventaId: str,
    usuario: dict = Depends(requiere_rol("cliente")),
    servicio: ConsultarPagosService = Depends(obtener_consultar_pagos_service),
):
    try:
        resultado = servicio.consultar(usuario.get("clienteId"), ventaId)
        # HU-015 Caso 2: lista vacía -> "La orden no tiene pagos registrados" (saldoPendiente = valorTotal).
        mensaje = "Pagos consultados exitosamente" if resultado["pagos"] else "La orden no tiene pagos registrados"
        # Respuesta exitosa: 200 "Pagos consultados exitosamente"; sin pagos -> 200 "La orden no tiene pagos registrados", con success, data y message.
        return respuesta(data=resultado, message=mensaje)
    # Error de negocio del servicio o del dominio -> su código HTTP y su mensaje exacto en message.
    except ErrorNegocio as error:
        return respuesta_error(error.mensaje, error.status_code, error.data)
    # Fallo inesperado (por ejemplo del repositorio) -> 500 "No fue posible consultar los pagos"
    except Exception:
        return respuesta_error("No fue posible consultar los pagos", 500)

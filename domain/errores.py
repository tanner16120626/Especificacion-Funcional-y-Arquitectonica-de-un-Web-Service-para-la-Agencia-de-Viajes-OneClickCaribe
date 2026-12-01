# Capa: domain.
# Qué hace: define los errores de negocio; cada uno lleva el código HTTP que el router devuelve
# con la estructura success, data y message.
# Historias: todas (HU-001 a HU-019) los usan para responder 400, 401, 402, 403, 404, 409 o 503.
"""Errores de negocio del dominio. El router los convierte en respuestas HTTP."""
from typing import Any


# Error base de negocio -> HTTP 400. Recibe el mensaje exacto de la historia y, opcionalmente,
# los datos que acompañan el error (data). Lo usan todas las validaciones de campos.
class ErrorNegocio(ValueError):
    """Una regla de negocio no se cumple. Se responde con código 400."""

    status_code = 400

    # Recibe el mensaje y los datos opcionales; los guarda para que el router arme la respuesta.
    def __init__(self, mensaje: str, data: Any = None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.data = data


# -> HTTP 409. Ejemplos: "La orden ya está pagada y no tiene saldo pendiente" (HU-013),
# "La reserva se confirma cuando la orden esté pagada en su totalidad" (HU-016).
class ConflictoError(ErrorNegocio):
    """El registro ya existe o el estado no permite la operación. Se responde con código 409."""

    status_code = 409


# -> HTTP 404. Ejemplos: "La orden de venta no existe", "La consulta no existe".
class NoEncontradoError(ErrorNegocio):
    """El recurso solicitado no existe. Se responde con código 404."""

    status_code = 404


# -> HTTP 403 "No tiene permisos para realizar esta acción" cuando el recurso es de otro cliente.
class PermisoDenegadoError(ErrorNegocio):
    """El recurso pertenece a otro usuario. Se responde con código 403."""

    status_code = 403


# -> HTTP 402 "La transacción fue rechazada por la entidad financiera" (HU-013, pasarela simulada).
class PagoRechazadoError(ErrorNegocio):
    """La pasarela de pagos rechazó la transacción. Se responde con código 402."""

    status_code = 402


# -> HTTP 503 "La pasarela de pagos no está disponible. Intente más tarde" (HU-013).
class PasarelaNoDisponibleError(ErrorNegocio):
    """La pasarela de pagos no responde. Se responde con código 503."""

    status_code = 503


# -> HTTP 401 en el webhook de HU-014: "La firma de la notificación es obligatoria"
# o "La firma de la notificación no es válida".
class FirmaInvalidaError(ErrorNegocio):
    """La notificación de la pasarela no tiene una firma válida. Se responde con código 401."""

    status_code = 401

# Capa: service (simula la API externa de la pasarela de pagos).
# Qué hace: responde de forma fija según los datos de pago y entrega la clave para firmar las notificaciones.
# Historias: HU-013 Pagar mi compra en línea; HU-014 Confirmar automáticamente mi pago por PSE.
"""Pasarela de pagos simulada (API externa). Responde de forma fija según los datos de pago.

Tarjeta (tarjeta_credito o tarjeta_debito), con datosPago:
- "tok_rechazado": la entidad financiera rechaza la transacción.
- "tok_no_disponible": la pasarela no responde.
- cualquier otro token con prefijo "tok_" (por ejemplo "tok_aprobado"): la transacción se aprueba.

PSE, con datosPago:
- "banco_no_disponible": la pasarela no responde.
- cualquier otro banco con prefijo "banco_" (por ejemplo "banco_bancolombia"): la transacción queda pendiente
  hasta que el banco la confirme (HU-014).

Notificaciones (HU-014): la pasarela firma cada notificación con HMAC-SHA256 en hexadecimal sobre la cadena
"transaccionId|estado|monto", con la clave compartida PASARELA_CLAVE_NOTIFICACIONES del .env o, si no está
definida, con la clave de prueba CLAVE_NOTIFICACIONES_POR_DEFECTO.
"""
import os

from domain.errores import PasarelaNoDisponibleError

# HU-014: clave de prueba cuando PASARELA_CLAVE_NOTIFICACIONES no está en el .env.
CLAVE_NOTIFICACIONES_POR_DEFECTO = "clave-pasarela-simulada-2026"

# HU-013: tok_rechazado -> la pasarela rechaza -> 402 "La transacción fue rechazada por la entidad financiera".
TOKEN_RECHAZADO = "tok_rechazado"
# HU-013: tok_no_disponible -> 503 "La pasarela de pagos no está disponible. Intente más tarde".
TOKEN_NO_DISPONIBLE = "tok_no_disponible"
# HU-013: banco_no_disponible (PSE) -> 503 "La pasarela de pagos no está disponible. Intente más tarde".
BANCO_NO_DISPONIBLE = "banco_no_disponible"


class PasarelaPagosSimulada:
    """Envía la transacción a la pasarela y devuelve su resultado: aprobado, rechazado o pendiente."""

    # HU-013: recibe el medio, los datos de pago, el monto y la transacción; devuelve "aprobado", "rechazado"
    # o "pendiente", o lanza PasarelaNoDisponibleError (503).
    def cobrar(self, medio_pago: str, datos_pago: str, monto: int, transaccion_id: str) -> str:
        datos = datos_pago.strip().lower()
        # HU-013: pasarela caída -> 503 "La pasarela de pagos no está disponible. Intente más tarde"
        if datos in (TOKEN_NO_DISPONIBLE, BANCO_NO_DISPONIBLE):
            raise PasarelaNoDisponibleError("La pasarela de pagos no está disponible. Intente más tarde")
        # HU-013: PSE queda pendiente hasta que la pasarela notifique con HU-014.
        if medio_pago == "pse":
            return "pendiente"
        # HU-013: tarjeta: tok_rechazado -> rechazado; cualquier otro token tok_ -> aprobado.
        return "rechazado" if datos == TOKEN_RECHAZADO else "aprobado"


# HU-014: devuelve la clave compartida para la firma HMAC-SHA256 de las notificaciones.
def clave_notificaciones() -> str:
    """Clave compartida con la pasarela para firmar las notificaciones."""
    return os.getenv("PASARELA_CLAVE_NOTIFICACIONES") or CLAVE_NOTIFICACIONES_POR_DEFECTO


# Instancia única de la pasarela simulada.
pasarela_pagos = PasarelaPagosSimulada()

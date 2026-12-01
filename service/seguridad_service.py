# Capa: service.
# Qué hace: cifra y verifica contraseñas (PBKDF2-SHA256) y crea y valida los tokens de acceso (JWT HS256).
# Historias: HU-001 (cifra la contraseña), HU-002 (crea el token) y todos los endpoints con token,
# de HU-003 a HU-019 (verifican el token; el 401 lo arma api/dependencias.py).
"""Servicio de seguridad: cifrado de contraseñas y tokens de acceso.

Usa únicamente la biblioteca estándar de Python. El token sigue el formato JWT
(HS256), firmado con SECRET_KEY y con la vigencia de ACCESS_TOKEN_EXPIRE_MINUTES,
ambos definidos en el archivo .env. Esta capa no depende de FastAPI.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time

# Iteraciones de PBKDF2 para cifrar las contraseñas.
ITERACIONES = 100_000


# Token sin firma válida o mal formado: dependencias.py responde 401 "Token de acceso inválido o ausente".
class TokenInvalidoError(ValueError):
    """El token no existe, está mal formado o su firma no coincide."""


# Token con la vigencia vencida: dependencias.py responde 401 "La sesión expiró. Inicie sesión nuevamente".
class TokenVencidoError(ValueError):
    """El token superó su vigencia."""


# Devuelve la clave SECRET_KEY del .env (o un valor de desarrollo) en bytes, para firmar los tokens.
def _clave_secreta() -> bytes:
    return os.getenv("SECRET_KEY", "cambia-este-valor-en-produccion").encode("utf-8")


# HU-002: devuelve la vigencia del token en minutos (ACCESS_TOKEN_EXPIRE_MINUTES del .env, 30 por defecto).
def minutos_vigencia() -> int:
    """Vigencia configurada del token, en minutos."""
    return int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))


# Recibe bytes; devuelve el texto en base64 URL sin el relleno "=" (formato JWT).
def _b64url(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")


# Recibe un texto base64 URL; devuelve los bytes, completando el relleno "=".
def _b64url_decodificar(texto: str) -> bytes:
    relleno = "=" * (-len(texto) % 4)
    return base64.urlsafe_b64decode(texto + relleno)


# HU-001: recibe la contraseña; devuelve "pbkdf2_sha256$iteraciones$sal$resumen" (nunca se guarda en texto plano).
def cifrar_contrasena(contrasena: str) -> str:
    """Devuelve la contraseña cifrada con PBKDF2-SHA256 y una sal aleatoria."""
    sal = secrets.token_hex(16)
    resumen = hashlib.pbkdf2_hmac("sha256", contrasena.encode("utf-8"), sal.encode("utf-8"), ITERACIONES)
    return f"pbkdf2_sha256${ITERACIONES}${sal}${resumen.hex()}"


# HU-002: recibe la contraseña y su versión cifrada; devuelve True si coinciden.
def verificar_contrasena(contrasena: str, cifrada: str) -> bool:
    """Compara una contraseña en texto plano con su versión cifrada."""
    try:
        _, iteraciones, sal, resumen = cifrada.split("$")
    except ValueError:
        return False
    # Recalcula el resumen con la misma sal e iteraciones y lo compara en tiempo constante.
    calculado = hashlib.pbkdf2_hmac("sha256", contrasena.encode("utf-8"), sal.encode("utf-8"), int(iteraciones))
    return hmac.compare_digest(calculado.hex(), resumen)


# HU-002: recibe los datos de la cuenta (sub, rol, clienteId); devuelve el token firmado.
def crear_token(datos: dict) -> str:
    """Crea un token firmado que incluye los datos recibidos y su vencimiento."""
    encabezado = {"alg": "HS256", "typ": "JWT"}
    ahora = int(time.time())
    # Vencimiento: exp = momento actual + minutos de vigencia * 60.
    carga = {**datos, "iat": ahora, "exp": ahora + minutos_vigencia() * 60}
    partes = [
        _b64url(json.dumps(encabezado, separators=(",", ":")).encode("utf-8")),
        _b64url(json.dumps(carga, separators=(",", ":")).encode("utf-8")),
    ]
    # Firma = HMAC-SHA256(SECRET_KEY, "encabezado.carga").
    firma = hmac.new(_clave_secreta(), ".".join(partes).encode("ascii"), hashlib.sha256).digest()
    return ".".join(partes + [_b64url(firma)])


# HU-003 a HU-019: recibe el token; devuelve sus datos o lanza TokenInvalidoError o TokenVencidoError.
def verificar_token(token: str) -> dict:
    """Valida la firma y la vigencia del token y devuelve sus datos."""
    try:
        encabezado, carga, firma = token.split(".")
        esperada = hmac.new(_clave_secreta(), f"{encabezado}.{carga}".encode("ascii"), hashlib.sha256).digest()
        # Firma distinta (token alterado) -> TokenInvalidoError -> 401 "Token de acceso inválido o ausente".
        if not hmac.compare_digest(_b64url(esperada), firma):
            raise TokenInvalidoError("Firma inválida")
        datos = json.loads(_b64url_decodificar(carga))
    except TokenInvalidoError:
        raise
    # Cualquier otro formato incorrecto también es TokenInvalidoError -> 401 "Token de acceso inválido o ausente".
    except Exception as error:
        raise TokenInvalidoError("Token mal formado") from error
    # exp anterior al momento actual -> TokenVencidoError -> 401 "La sesión expiró. Inicie sesión nuevamente".
    if int(datos.get("exp", 0)) < int(time.time()):
        raise TokenVencidoError("Token vencido")
    return datos

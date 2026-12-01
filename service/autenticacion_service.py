# Capa: service.
# Qué hace: valida las credenciales del usuario y entrega el token de acceso con su rol.
# Historias: HU-002 Iniciar sesión en el portal.
"""Servicio de autenticación: valida las credenciales y entrega el token de acceso."""
from domain.autenticacion import CredencialesInvalidasError, LoginRequest
from repository.cliente_repository import ClienteRepository
from service.seguridad_service import crear_token, minutos_vigencia, verificar_contrasena

# HU-002: mensaje único para correo inexistente o contraseña incorrecta (no revela cuál falló).
MENSAJE_CREDENCIALES_INVALIDAS = "Correo o contraseña incorrectos"


class IniciarSesionService:
    """Caso de uso del inicio de sesión."""

    # Recibe el repositorio de clientes y cuentas.
    def __init__(self, repositorio: ClienteRepository):
        self._repositorio = repositorio

    # HU-002: recibe LoginRequest; devuelve accessToken, tipoToken, expiraEnMinutos, rol y clienteId.
    def iniciar_sesion(self, datos: LoginRequest) -> dict:
        """HU-002: valida correo y contraseña y devuelve un token firmado con vigencia limitada."""
        cuenta = self._repositorio.buscar_cuenta_por_correo(datos.correo)
        # HU-002: correo no registrado o contraseña distinta -> 401 "Correo o contraseña incorrectos"
        if cuenta is None or not verificar_contrasena(datos.contrasena, cuenta["contrasenaCifrada"]):
            raise CredencialesInvalidasError(MENSAJE_CREDENCIALES_INVALIDAS)
        # El token lleva la cuenta (sub), el rol (cliente, administradora o asesor) y el clienteId;
        # requiere_rol (api/dependencias.py) usa el rol para permitir o negar cada endpoint.
        token = crear_token({"sub": cuenta["cuentaId"], "rol": cuenta["rol"], "clienteId": cuenta["clienteId"]})
        return {
            "accessToken": token,
            "tipoToken": "bearer",
            "expiraEnMinutos": minutos_vigencia(),
            "rol": cuenta["rol"],
            "clienteId": cuenta["clienteId"],
        }

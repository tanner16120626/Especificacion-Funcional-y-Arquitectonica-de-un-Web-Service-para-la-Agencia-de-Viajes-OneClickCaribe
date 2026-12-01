# Capa: repository.
# Qué hace: guarda en memoria los clientes y sus cuentas de acceso, y los busca por documento, id o correo.
# Historias: HU-001 Registrarme en el portal; HU-002 Iniciar sesión en el portal; HU-003 Consultar mi perfil;
# HU-004 Actualizar mis datos de contacto. También lo usa HU-013/HU-014 para la factura (cliente titular).
"""Repositorio en memoria de clientes y de sus cuentas de acceso."""
from typing import Optional

from repository.datos_iniciales import CLIENTES, CUENTAS, copia

# HU-001: el primer cliente registrado recibe CLI-00188.
CONSECUTIVO_INICIAL = 188


class ClienteRepository:
    """Guarda y consulta clientes y cuentas en la base de datos temporal."""

    # Carga una copia de los clientes y cuentas precargados en datos_iniciales.py.
    def __init__(self):
        self._clientes = copia(CLIENTES)
        self._cuentas = copia(CUENTAS)

    # HU-001: recibe un documento; devuelve el cliente o None (409 si ya existe, en el servicio).
    def buscar_por_documento(self, documento: str) -> Optional[dict]:
        return next((c for c in self._clientes if c["documento"] == documento), None)

    # HU-003, HU-004 y HU-013: recibe el clienteId; devuelve el cliente o None.
    def buscar_por_id(self, cliente_id: str) -> Optional[dict]:
        return next((c for c in self._clientes if c["clienteId"] == cliente_id), None)

    # HU-001 y HU-002: recibe un correo; devuelve la cuenta (sin distinguir mayúsculas) o None.
    def buscar_cuenta_por_correo(self, correo: str) -> Optional[dict]:
        correo = (correo or "").strip().lower()
        return next((c for c in self._cuentas if (c["correo"] or "").strip().lower() == correo), None)

    # HU-004: recibe un correo y el cliente que lo pide; devuelve True si el correo es de otro cliente o cuenta.
    def correo_en_uso_por_otro(self, correo: str, cliente_id: str) -> bool:
        """Indica si el correo pertenece a otro cliente o a una cuenta que no es la del cliente."""
        correo = (correo or "").strip().lower()
        en_clientes = any((c["correo"] or "").strip().lower() == correo and c["clienteId"] != cliente_id
                          for c in self._clientes)
        en_cuentas = any((c["correo"] or "").strip().lower() == correo and c["clienteId"] != cliente_id
                         for c in self._cuentas)
        return en_clientes or en_cuentas

    # HU-004: recibe el cliente, el teléfono, el correo y la fecha; actualiza el cliente y el correo de su cuenta
    # de acceso, y devuelve el cliente actualizado.
    def actualizar_contacto(self, cliente_id: str, telefono: Optional[str], correo: Optional[str],
                            fecha_actualizacion: str) -> dict:
        """Actualiza el contacto del cliente y el correo de su cuenta de acceso."""
        cliente = self.buscar_por_id(cliente_id)
        cliente["telefono"] = telefono
        cliente["correo"] = correo
        cliente["fechaActualizacion"] = fecha_actualizacion
        for cuenta in self._cuentas:
            if cuenta["clienteId"] == cliente_id:
                cuenta["correo"] = correo
        return cliente

    # HU-001: devuelve el siguiente CLI-xxxxx libre, empezando en CLI-00188.
    def siguiente_cliente_id(self) -> str:
        usados = {int(c["clienteId"].split("-")[1]) for c in self._clientes}
        numero = CONSECUTIVO_INICIAL
        while numero in usados:
            numero += 1
        return f"CLI-{numero:05d}"

    # HU-001: devuelve el siguiente CTA-xxx (el mayor + 1).
    def siguiente_cuenta_id(self) -> str:
        mayor = max((int(c["cuentaId"].split("-")[1]) for c in self._cuentas), default=0)
        return f"CTA-{mayor + 1:03d}"

    # HU-001: recibe el cliente y su cuenta; los guarda y devuelve el cliente.
    def guardar(self, cliente: dict, cuenta: dict) -> dict:
        self._clientes.append(cliente)
        self._cuentas.append(cuenta)
        return cliente


# Instancia única: todos los routers usan este mismo repositorio, así los datos se comparten en la sesión.
cliente_repository = ClienteRepository()

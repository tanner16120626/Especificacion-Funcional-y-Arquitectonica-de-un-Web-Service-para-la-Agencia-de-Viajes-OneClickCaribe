# Capa: repository.
# Qué hace: guarda en memoria los proveedores, los busca por NIT o id y cambia su estado.
# Historias: HU-005 Registrar un proveedor con su comisión pactada; HU-006 Desactivar o reactivar un proveedor;
# HU-007 y HU-008 (solo se ofrecen proveedores activos, RN-13).
"""Repositorio en memoria de proveedores."""
from typing import Optional

from repository.datos_iniciales import PROVEEDORES, copia


class ProveedorRepository:
    """Guarda y consulta proveedores en la base de datos temporal."""

    # Carga una copia de los proveedores precargados.
    def __init__(self):
        self._proveedores = copia(PROVEEDORES)

    # HU-005: recibe un NIT; devuelve el proveedor o None (409 si ya existe, en el servicio).
    def buscar_por_nit(self, nit: str) -> Optional[dict]:
        nit = (nit or "").strip()
        return next((p for p in self._proveedores if p["nit"] == nit), None)

    # HU-006, HU-007 y HU-008: recibe el proveedorId; devuelve el proveedor o None.
    def buscar_por_id(self, proveedor_id: str) -> Optional[dict]:
        return next((p for p in self._proveedores if p["proveedorId"] == proveedor_id), None)

    # HU-006: recibe el proveedor, el estado, el motivo y la fecha; guarda el cambio y devuelve el proveedor.
    # El proveedor nunca se elimina.
    def cambiar_estado(self, proveedor_id: str, estado: str, motivo: str, fecha_cambio_estado: str) -> dict:
        """Cambia el estado del proveedor. El proveedor nunca se elimina."""
        proveedor = self.buscar_por_id(proveedor_id)
        proveedor["estado"] = estado
        proveedor["motivo"] = motivo
        proveedor["fechaCambioEstado"] = fecha_cambio_estado
        return proveedor

    # HU-005: devuelve el siguiente PRV-xxxx (el mayor + 1).
    def siguiente_proveedor_id(self) -> str:
        mayor = max((int(p["proveedorId"].split("-")[1]) for p in self._proveedores), default=0)
        return f"PRV-{mayor + 1:04d}"

    # HU-005: recibe el proveedor nuevo; lo guarda y lo devuelve.
    def guardar(self, proveedor: dict) -> dict:
        self._proveedores.append(proveedor)
        return proveedor


# Instancia única compartida por todos los routers.
proveedor_repository = ProveedorRepository()

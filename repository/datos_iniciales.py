# Capa: repository.
# Qué hace: datos precargados de la base de datos temporal en memoria; cada repositorio copia aquí sus registros.
# Historias: son las precondiciones de las pruebas de HU-001 a HU-019 (ver cada bloque).
"""Datos iniciales del repositorio en memoria (base de datos temporal).

Cada repositorio carga desde aquí sus registros al iniciar la aplicación. Los datos
se reinician cada vez que el servidor se reinicia. Las fechas de las cotizaciones
vigentes se calculan al iniciar, para que siempre estén dentro de su vigencia.
"""
from copy import deepcopy
from datetime import datetime, timedelta, timezone

# Zona horaria de Colombia (UTC-5) para todas las fechas.
ZONA_COLOMBIA = timezone(timedelta(hours=-5))
# Fecha y hora al iniciar el servidor: las cotizaciones vigentes se precargan con esta fecha.
_AHORA = datetime.now(ZONA_COLOMBIA).replace(microsecond=0)
# Fin del día de hoy (23:59:59): vigencia de las cotizaciones que se emiten hoy (RN-28).
_FIN_DEL_DIA = _AHORA.replace(hour=23, minute=59, second=59)
_HOY = _AHORA.isoformat()

# CTA-002 (Luis, cliente CLI-00190): se usa para probar el 403 de otro cliente en HU-003 a HU-019 y el 409
# de correo repetido en HU-004 (lagomez@correo.com).
# CTA-003 (administradora): se usa en HU-005 y HU-006 (rol administradora) y para el 403 de los endpoints
# de cliente y de asesor.
# CTA-004 (asesor): se usa en HU-019 (rol asesor).
# Cuentas de acceso. Contraseñas de prueba: Luis2026*, Admin2026*, Asesor2026*.
# La cliente CLI-00188 (mfrojas@correo.com) no se precarga: se registra al probar HU-001.
CUENTAS = [
    {"cuentaId": "CTA-002", "correo": "lagomez@correo.com", "rol": "cliente", "clienteId": "CLI-00190",
     "contrasenaCifrada": "pbkdf2_sha256$100000$c10e92ab53dc0ef802bff793607804eb$0277b8c8bbe034b33503716a3c34b1f4f55967036c93b7ca9bb57e46e5054dde"},
    {"cuentaId": "CTA-003", "correo": "admin@oneclickcaribe.com", "rol": "administradora", "clienteId": None,
     "contrasenaCifrada": "pbkdf2_sha256$100000$b70cf0f340fcebfecf6781e252854cc1$1aaeb7cd6ad4b54ea3225cdd2fc0b65c28d53fb340d42947c3f070e2a55d5634"},
    {"cuentaId": "CTA-004", "correo": "asesor@oneclickcaribe.com", "rol": "asesor", "clienteId": None,
     "contrasenaCifrada": "pbkdf2_sha256$100000$6f8664f51172affdb831729b1bbe447e$cd3103952d8806efee2c49a2e4e22f55fc926183e6f3c23298306cfa902a449f"},
]

# CLI-00190 Luis Andrés Gómez Pérez: cliente precargado dueño de la cuenta CTA-002 (ver arriba).
CLIENTES = [
    {"clienteId": "CLI-00190", "documento": "1095123456", "nombre": "Luis Andrés Gómez Pérez",
     "telefono": "+573157654321", "correo": "lagomez@correo.com", "nacionalidad": "CO", "tipoCliente": "individual",
     "autorizacionDatos": {"aceptada": True, "versionPolitica": "1.0", "fechaAutorizacion": "2026-11-02T10:30:00-05:00"},
     "fechaRegistro": "2026-11-02T10:30:00-05:00"},
]

# Proveedores precargados:
# PRV-0003 Avianca S.A. (aerolínea, comisión 0, RN-22): tiquete aéreo en HU-007 y HU-008.
# PRV-0021 PriceTravel Colombia S.A.S. (12 %): hospedaje y traslado en Cancún; HU-006 lo desactiva y lo reactiva.
# PRV-0022 HotelDo S.A.S. (12 %): hospedaje en Ciudad de México.
# PRV-0031 Assist1 Colombia S.A.S. (12 %): asistencia médica.
# PRV-0040 Viajes del Sol S.A.S.: inactivo, por eso no aparece en el catálogo (RN-13, HU-007 y HU-008).
PROVEEDORES = [
    {"proveedorId": "PRV-0003", "nit": "890100577-6", "razonSocial": "Avianca S.A.", "tipoProveedor": "aerolinea",
     "porcentajeComision": 0, "servicios": ["tiquete_aereo"], "destinos": ["Cancún", "Ciudad de México"], "estado": "activo"},
    {"proveedorId": "PRV-0021", "nit": "900555111-2", "razonSocial": "PriceTravel Colombia S.A.S.", "tipoProveedor": "mayorista",
     "porcentajeComision": 12, "servicios": ["hospedaje", "traslado"], "destinos": ["Cancún"], "estado": "activo"},
    {"proveedorId": "PRV-0022", "nit": "900777333-1", "razonSocial": "HotelDo S.A.S.", "tipoProveedor": "mayorista",
     "porcentajeComision": 12, "servicios": ["hospedaje"], "destinos": ["Ciudad de México"], "estado": "activo"},
    {"proveedorId": "PRV-0031", "nit": "900888444-5", "razonSocial": "Assist1 Colombia S.A.S.", "tipoProveedor": "aseguradora",
     "porcentajeComision": 12, "servicios": ["asistencia_medica"], "destinos": ["Cancún", "Ciudad de México"], "estado": "activo"},
    {"proveedorId": "PRV-0040", "nit": "900999555-8", "razonSocial": "Viajes del Sol S.A.S.", "tipoProveedor": "mayorista",
     "porcentajeComision": 12, "servicios": ["hospedaje"], "destinos": ["Cancún"], "estado": "inactivo"},
]

# Tarifas netas del catálogo de Cancún (SRV-001 a SRV-005) que usan HU-007 y HU-008.
# Tarifas netas por adulto y por menor (COP). La consulta en tiempo real al proveedor se simula con estos datos.
TARIFAS = [
    # SRV-001: tiquete aéreo de Avianca.
    {"servicioId": "SRV-001", "proveedorId": "PRV-0003", "tipoServicio": "tiquete_aereo", "destino": "Cancún",
     "tarifaNetaAdulto": 1980000, "tarifaNetaMenor": 1782000, "sinCupo": []},
    # SRV-002: hospedaje de PriceTravel; sin cupo del 2026-12-24 al 2026-12-31 (RN-20, HU-008 Caso 2).
    {"servicioId": "SRV-002", "proveedorId": "PRV-0021", "tipoServicio": "hospedaje", "destino": "Cancún",
     "tarifaNetaAdulto": 1450000, "tarifaNetaMenor": 725000, "sinCupo": [{"desde": "2026-12-24", "hasta": "2026-12-31"}]},
    # SRV-003: traslado de PriceTravel.
    {"servicioId": "SRV-003", "proveedorId": "PRV-0021", "tipoServicio": "traslado", "destino": "Cancún",
     "tarifaNetaAdulto": 210000, "tarifaNetaMenor": 105000, "sinCupo": []},
    # SRV-004: asistencia médica de Assist1 (la misma tarifa para adulto y menor).
    {"servicioId": "SRV-004", "proveedorId": "PRV-0031", "tipoServicio": "asistencia_medica", "destino": "Cancún",
     "tarifaNetaAdulto": 180000, "tarifaNetaMenor": 180000, "sinCupo": []},
    # SRV-005: hospedaje de Viajes del Sol, proveedor inactivo: no se ofrece (RN-13).
    {"servicioId": "SRV-005", "proveedorId": "PRV-0040", "tipoServicio": "hospedaje", "destino": "Cancún",
     "tarifaNetaAdulto": 1300000, "tarifaNetaMenor": 650000, "sinCupo": []},
]

# Detalle de las cotizaciones y órdenes precargadas de Cancún para 2 adultos:
# precio al cliente = redondeo(neto * (100 + comisión) / 100) (RN-22); el tiquete aéreo va al valor neto.
# Valor por pasajero = 1.980.000 + 1.624.000 + 235.200 + 201.600 = 4.040.800; total 2 pasajeros = 8.081.600.
_DETALLE_CANCUN = [
    {"tipoServicio": "tiquete_aereo", "proveedorId": "PRV-0003", "proveedor": "Avianca S.A.", "tarifaNeta": 1980000, "porcentajeComision": 0, "precioVentaPorPasajero": 1980000},
    {"tipoServicio": "hospedaje", "proveedorId": "PRV-0021", "proveedor": "PriceTravel Colombia S.A.S.", "tarifaNeta": 1450000, "porcentajeComision": 12, "precioVentaPorPasajero": 1624000},
    {"tipoServicio": "traslado", "proveedorId": "PRV-0021", "proveedor": "PriceTravel Colombia S.A.S.", "tarifaNeta": 210000, "porcentajeComision": 12, "precioVentaPorPasajero": 235200},
    {"tipoServicio": "asistencia_medica", "proveedorId": "PRV-0031", "proveedor": "Assist1 Colombia S.A.S.", "tarifaNeta": 180000, "porcentajeComision": 12, "precioVentaPorPasajero": 201600},
]
# Pasajeros de las cotizaciones precargadas: dos adultos.
_PASAJEROS = [{"nombre": "María Fernanda Rojas Díaz", "edad": 32}, {"nombre": "Andrés Felipe Rojas", "edad": 33}]


# Recibe el valor por pasajero; devuelve los pasajeros con ese valor.
def _pasajeros(valor):
    """Pasajeros adultos de las cotizaciones precargadas, con el valor de cada uno."""
    return [{**p, "valor": valor} for p in deepcopy(_PASAJEROS)]


# Recibe id, estado, fecha de emisión y vigencia; devuelve una cotización de Cancún de la cliente CLI-00188
# (la cliente que se registra con HU-001).
def _cotizacion(cotizacion_id, estado, emision, vigencia):
    return {"cotizacionId": cotizacion_id, "clienteId": "CLI-00188", "destino": "Cancún",
            "fechaInicio": "2026-12-10", "fechaFin": "2026-12-15", "pasajeros": _pasajeros(4040800),
            "tipoAcomodacion": "doble", "detalle": deepcopy(_DETALLE_CANCUN), "cantidadPasajeros": 2,
            "valorPorPasajero": 4040800, "totalCotizacion": 8081600, "comisionTotal": 441600,
            "fechaEmision": emision, "vigenteHasta": vigencia, "estado": estado,
            "respuesta": "aceptada" if estado == "aceptada" else None, "motivo": None}


# Cotizaciones precargadas de la cliente CLI-00188:
COTIZACIONES = [
    # COT-00040: aceptada; ya tiene la orden VEN-00010 (pagada).
    _cotizacion("COT-00040", "aceptada", "2026-11-02T09:00:00-05:00", "2026-11-02T23:59:59-05:00"),
    # COT-00044: aceptada; ya tiene la orden VEN-00012 (pendiente de pago).
    _cotizacion("COT-00044", "aceptada", "2026-11-04T10:00:00-05:00", "2026-11-04T23:59:59-05:00"),
    # COT-00045: aceptada, vigente hoy y sin orden: HU-011 Caso 1 genera con ella la orden VEN-00014,
    # que luego se paga en HU-013 y HU-014.
    _cotizacion("COT-00045", "aceptada", _HOY, _FIN_DEL_DIA.isoformat()),
    # COT-00046: emitida y vigente hoy: HU-009 Caso 1 la consulta y HU-010 la responde; HU-011 Caso 4
    # la usa después de rechazarla.
    _cotizacion("COT-00046", "emitida", _HOY, _FIN_DEL_DIA.isoformat()),
    # COT-00031: vencida (2026-10-21, Cartagena): HU-009 y HU-010 prueban la cotización vencida (RN-28);
    # es la cotización de la orden VEN-00013.
    {**_cotizacion("COT-00031", "vencida", "2026-10-21T09:40:00-05:00", "2026-10-21T23:59:59-05:00"),
     "destino": "Cartagena", "pasajeros": _pasajeros(1575000), "detalle": [], "valorPorPasajero": 1575000,
     "totalCotizacion": 3150000, "comisionTotal": 0},
]


# Recibe los datos de la orden; devuelve una orden de la cliente CLI-00188.
# saldoPendiente = valorTotal - totalAprobado (RN-45).
def _venta(venta_id, cotizacion_id, modalidad, fecha_limite, total_aprobado, estado, total=8081600, segmentos=True):
    return {"ventaId": venta_id, "cotizacionId": cotizacion_id, "clienteId": "CLI-00188", "valorTotal": total,
            "modalidadPago": modalidad, "fechaLimiteSaldo": fecha_limite, "totalAprobado": total_aprobado,
            "saldoPendiente": total - total_aprobado, "estado": estado,
            "segmentos": deepcopy(_DETALLE_CANCUN) if segmentos else [], "fechaCreacion": "2026-11-04T11:05:00-05:00"}


# Órdenes precargadas de la cliente CLI-00188:
VENTAS = [
    # VEN-00010: pagada (PAG-00020), con la reserva RES-00008 y la factura FAC-00006: HU-012 Caso 2,
    # HU-016 Caso 1, HU-017 Caso 1 y las consultas posventa de HU-018 y HU-019.
    _venta("VEN-00010", "COT-00040", "total", None, 8081600, "pagada"),
    # VEN-00012: pendiente de pago, sin abonos, saldo 8.081.600: HU-012 Caso 1, HU-013 (abono y PSE),
    # HU-014 (aprobación del PSE) y HU-015 Caso 1.
    _venta("VEN-00012", "COT-00044", "parcial", "2026-11-30", 0, "pendiente_pago"),
    # VEN-00013: pendiente de pago y sin pagos, valor 3.150.000: HU-015 Caso 2 y el 409 de HU-016 y HU-017.
    _venta("VEN-00013", "COT-00031", "total", None, 0, "pendiente_pago", total=3150000, segmentos=False),
]

# PAG-00020 (TRX-5580001): pago aprobado que dejó pagada la orden VEN-00010 (HU-013, HU-015).
PAGOS = [
    {"pagoId": "PAG-00020", "ventaId": "VEN-00010", "transaccionId": "TRX-5580001", "medioPago": "tarjeta_credito",
     "monto": 8081600, "estado": "aprobado", "claveIdempotencia": "seed-ven-00010", "fechaPago": "2026-11-02T10:00:00-05:00"},
]

# Liquidaciones a proveedores de VEN-00010 (RN-48, RN-49): montoPagado = neto; comisión = cobrado - neto.
LIQUIDACIONES = [
    {"ventaId": "VEN-00010", "proveedorId": "PRV-0003", "valorCobradoCliente": 3960000, "comisionRetenida": 0, "montoPagado": 3960000},
    {"ventaId": "VEN-00010", "proveedorId": "PRV-0021", "valorCobradoCliente": 3718400, "comisionRetenida": 398400, "montoPagado": 3320000},
    {"ventaId": "VEN-00010", "proveedorId": "PRV-0031", "valorCobradoCliente": 403200, "comisionRetenida": 43200, "montoPagado": 360000},
]

# RES-00008: reserva confirmada de VEN-00010 con un localizador por servicio (HU-012 y HU-016 Caso 1).
RESERVAS = [
    {"reservaId": "RES-00008", "ventaId": "VEN-00010", "estado": "confirmada", "fechaConfirmacion": "2026-11-02T10:00:05-05:00",
     "segmentos": [
         {"tipoServicio": "tiquete_aereo", "proveedor": "Avianca S.A.", "localizador": "AV7KQ2"},
         {"tipoServicio": "hospedaje", "proveedor": "PriceTravel Colombia S.A.S.", "localizador": "PT-558201"},
         {"tipoServicio": "traslado", "proveedor": "PriceTravel Colombia S.A.S.", "localizador": "PT-558202"},
         {"tipoServicio": "asistencia_medica", "proveedor": "Assist1 Colombia S.A.S.", "localizador": "AS1-90321"}]},
]

# FAC-00006: factura emitida de VEN-00010 a nombre de la cliente titular (HU-012 y HU-017 Caso 1).
FACTURAS = [
    {"facturaId": "FAC-00006", "numeroFactura": "OCC-2026-00006", "cufe": "SIM-8f3a2c91d7e4", "ventaId": "VEN-00010",
     "documentoCliente": "1098765432", "nombreCliente": "María Fernanda Rojas Díaz", "valorTotal": 8081600,
     "fechaEmision": "2026-11-02T10:00:05-05:00", "estado": "emitida"},
]

# Consultas posventa precargadas de la orden VEN-00010:
CONSULTAS_POSVENTA = [
    # CON-00019: cerrada: HU-019 Caso 4 -> 400 "La consulta ya está cerrada".
    {"consultaId": "CON-00019", "ventaId": "VEN-00010", "categoria": "documentos", "descripcion": "¿Necesito visa para México?",
     "estado": "cerrada", "respuesta": "Con pasaporte colombiano vigente no requiere visa para turismo.", "asesor": "Asesor One Click Caribe",
     "fechaRegistro": "2026-11-03T08:00:00-05:00", "fechaRespuesta": "2026-11-03T09:00:00-05:00"},
    # CON-00021: abierta: HU-019 Caso 1 la responde y la cierra.
    {"consultaId": "CON-00021", "ventaId": "VEN-00010", "categoria": "equipaje", "descripcion": "¿Cuántas maletas puedo llevar en el vuelo?",
     "estado": "abierta", "respuesta": None, "asesor": None, "fechaRegistro": "2026-11-06T08:45:00-05:00", "fechaRespuesta": None},
    # CON-00022: abierta: HU-019 Caso 2 la responde sin cerrar (queda en_atencion).
    {"consultaId": "CON-00022", "ventaId": "VEN-00010", "categoria": "check_in", "descripcion": "¿Cuándo puedo hacer el check-in del vuelo?",
     "estado": "abierta", "respuesta": None, "asesor": None, "fechaRegistro": "2026-11-06T09:00:00-05:00", "fechaRespuesta": None},
]


# Recibe una lista de registros; devuelve una copia independiente para cada repositorio.
def copia(datos):
    """Devuelve una copia independiente, para que cada repositorio tenga sus propios datos."""
    return deepcopy(datos)

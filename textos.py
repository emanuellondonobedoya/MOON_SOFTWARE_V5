# -*- coding: utf-8 -*-
"""
Moon Aerolínea · Textos de la aplicación (textos.py)

Para qué sirve: es la ÚNICA fuente de los títulos y ayudas. La usan las pantallas, la página de Ayuda y el asistente MIA.
Para cambiar cómo se llama un módulo o qué explica, edite solo este archivo.

Cada módulo tiene:
  titulo, icono  → como aparece en el menú
  para_que       → 2 o 3 líneas: para qué sirve
  quien          → quién lo usa
  pasos          → recorrido corto de 3 pasos (se muestra la primera vez)
  funciones      → [(función, dónde está, explicación)]
"""
from __future__ import annotations

MODULOS = {
    "inicio": {
        "titulo": "Inicio", "icono": "🏠",
        "para_que": "Es su página de llegada. Muestra sus tareas, los avisos que necesitan su atención y accesos a los módulos que puede usar.",
        "quien": "Todo el personal.",
        "pasos": ["Mire arriba los avisos: licencias por vencer, solicitudes y saldos de combustible.",
                  "Revise «Mi día»: sus tareas y objetivos.",
                  "Entre a un módulo desde el menú de la izquierda."],
        "funciones": [("Avisos", "Inicio", "Lo que necesita su atención hoy, según sus permisos.")]},
    "pilotos": {
        "titulo": "Subir documentos de vuelo", "icono": "📤",
        "para_que": "Aquí se suben el recibo de combustible, el manifiesto de vuelo y el libro de vuelo, en foto o PDF. "
                    "El sistema los lee solo; usted compara y guarda. También puede llenarlos a mano.",
        "quien": "Pilotos, operaciones y personal administrativo.",
        "pasos": ["Elija el tipo de documento y suba una o varias fotos o PDF (o pulse «Llenar a mano»).",
                  "Pulse «Leer documento» y compare cada dato con el papel. Lo dudoso sale en amarillo.",
                  "Marque la casilla de confirmación y guarde."],
        "funciones": [("Subir varios archivos a la vez", "Subir documentos de vuelo", "Puede escoger muchas fotos o PDF juntos. Un PDF de varias hojas se separa en un documento por hoja."),
                      ("Llenar a mano", "Subir documentos de vuelo", "Si la foto no se lee o no tiene el documento, llene el formulario. Después puede adjuntar el soporte."),
                      ("Adjuntar el soporte después", "Subir documentos de vuelo → Mis envíos", "Agrega la foto o el PDF a un registro que se llenó a mano.")]},
    "operaciones": {
        "titulo": "Operaciones", "icono": "🛫",
        "para_que": "Con los libros y manifiestos guardados, el sistema arma solo el archivo para la Aerocivil. "
                    "Aquí se revisa, se completa lo que falta y se descarga en Excel.",
        "quien": "Operaciones y despacho.",
        "pasos": ["En «Archivo Aerocivil» elija las fechas y pulse «Actualizar con los documentos».",
                  "Pulse «Ver lo que falta» y complete las celdas (los chárter se llenan a mano).",
                  "Descargue el Excel oficial de 27 columnas."],
        "funciones": [("Descargar el archivo para la Aerocivil", "Operaciones → Archivo Aerocivil", "Excel de 27 columnas con el formato MO-A3-013. El oficial se activa cuando no falta nada; el borrador siempre está disponible."),
                      ("Manifiestos de vuelo", "Operaciones → Manifiestos de vuelo", "Tabla de todos los manifiestos: pasajeros, carga en libras y en kilos, y si los números cuadran."),
                      ("Bases de datos", "Operaciones → Bases de datos", "Aviones, modelos, catálogo de vuelos (la hoja BD del Excel) y rutas chárter. Se editan, se descargan y se cargan desde Excel."),
                      ("Itinerario", "Operaciones → Itinerario", "Compara lo programado con lo volado y avisa si faltan documentos.")]},
    "licencias": {
        "titulo": "Licencias y cursos", "icono": "🪪",
        "para_que": "Controla el vencimiento de licencias, certificados médicos y cursos de todo el personal, de aire y de tierra, con colores según la urgencia.",
        "quien": "Operaciones y los jefes de cada área.",
        "pasos": ["Mire las tarjetas: negro vencida, rojo urgente, amarillo próxima, verde vigente.",
                  "En «Para hoy» están las personas por contactar, con botón de WhatsApp.",
                  "Para un curso de varias personas use «Registrar curso en grupo» y pegue las cédulas."],
        "funciones": [("Registrar curso en grupo", "Licencias y cursos → Registrar en grupo", "Pegue las cédulas de quienes hicieron el curso y se guarda para todos a la vez."),
                      ("Cambiar los días de aviso", "Licencias y cursos → Configurar", "Define con cuántos días de anticipación avisa el sistema.")]},
    "contabilidad": {
        "titulo": "Contabilidad", "icono": "💼",
        "para_que": "Reúne los recibos de combustible con su valor, el IVA y la ruta; calcula el pago de pilotos con los tiempos fijos por ruta; y prepara los archivos para Siigo.",
        "quien": "Contabilidad.",
        "pasos": ["En «Combustible» revise los recibos del mes y descargue el plano de combustible.",
                  "En «Pago de pilotos» digite solo los chárter, adicionales y novedades; lo demás se calcula solo.",
                  "Descargue el Excel de liquidación, igual al que ya usa."],
        "funciones": [("Plano de combustible por recibo", "Contabilidad → Combustible", "Excel con recibo, ruta, galones, precio, valor, IVA, tratamiento del IVA y cuenta contable."),
                      ("Pago de pilotos", "Contabilidad → Pago de pilotos", "Tiempo fijo por ruta, tiempo manual con motivo, minutos por encima de 1.800 y total a pagar."),
                      ("Tiempo por ruta", "Contabilidad → Precios y fórmulas", "Tabla de minutos fijos por ruta para el pago de pilotos."),
                      ("Facturas del proveedor", "Contabilidad → Facturas del proveedor", "Cargue la factura electrónica (XML de la DIAN) y el IVA se reparte entre sus recibos."),
                      ("Siigo", "Contabilidad → Siigo", "Archivo listo para cargar en Siigo.")]},
    "bolsa": {
        "titulo": "Bolsa de combustible", "icono": "⛽",
        "para_que": "Muestra cuánto dinero queda disponible con cada proveedor de combustible, o cuánto se le debe. Cada recibo guardado se descuenta solo.",
        "quien": "Administración, Contabilidad y Gerencia.",
        "pasos": ["Registre la recarga inicial de cada proveedor.",
                  "Ponga el límite de alerta, en pesos o en días.",
                  "Revise el semáforo: verde hay saldo, amarillo queda poco, rojo se le debe al proveedor."],
        "funciones": [("Registrar una recarga", "Bolsa de combustible → Recargas y ajustes", "Suma dinero a la bolsa de un proveedor, con su soporte."),
                      ("Límite de alerta", "Bolsa de combustible → Proveedores y límites", "Avisa cuando el saldo baja de un valor en pesos o alcanza para pocos días.")]},
    "cxp": {
        "titulo": "Cuentas por pagar", "icono": "🧾",
        "para_que": "Es el tablero de cuentas por pagar: total, vencido, por vencer, gastos de viaje y anticipos, por empresa y moneda. Se alimenta con el reporte de Siigo.",
        "quien": "Contabilidad y Tesorería.",
        "pasos": ["Cargue el Excel de cuentas por pagar de Siigo.",
                  "Revise lo vencido y lo que vence esta semana.",
                  "Seleccione las facturas, vea el total y márquelas como pagadas o descargue el archivo para el banco."],
        "funciones": [("Marcar facturas pagadas", "Cuentas por pagar → Detalle", "Seleccione las facturas y marque «Pagada» o «No pagar»."),
                      ("Archivo para el banco", "Cuentas por pagar → Detalle", "Descarga los pagos seleccionados con la plantilla de cada banco.")]},
    "solicitudes": {
        "titulo": "PQRS · Mis solicitudes", "icono": "📨",
        "para_que": "Aquí registra una petición, queja, reclamo, sugerencia o una tarea para otra área. Cada una recibe un número y usted ve en qué va.",
        "quien": "Todo el personal.",
        "pasos": ["Pulse «Nueva solicitud», elija el tipo y el área.", "Escriba qué necesita y adjunte soportes si los tiene.",
                  "Siga el estado y la respuesta en «Mis solicitudes»."],
        "funciones": [("Ver el estado de una solicitud", "PQRS · Mis solicitudes", "Naranja pendiente, azul en trámite, verde resuelta, rojo rechazada."),
                      ("Responder solicitudes", "PQRS → Bandeja de mi área", "Para quienes atienden: cambiar el estado, responder y asignar responsable.")]},
    "compras": {
        "titulo": "Solicitar una compra", "icono": "🛒",
        "para_que": "Pida lo que necesita para trabajar y explique el motivo de compra. La dirección administrativa la aprueba y compras la gestiona.",
        "quien": "Todo el personal.",
        "pasos": ["Escriba qué necesita, cuántas unidades y el motivo de compra.", "La dirección administrativa la aprueba o la rechaza con una respuesta.",
                  "Usted ve cuando está en compra y cuando se entrega."],
        "funciones": [("Aprobar compras", "Solicitar una compra → Por aprobar", "Para la dirección administrativa o a quien Gerencia autorice."),
                      ("Gestionar compras", "Solicitar una compra → Para comprar", "Para la auxiliar administrativa: marcar en compra y entregada.")]},
    "buzon": {
        "titulo": "Buzón de quejas y denuncias", "icono": "🔒",
        "para_que": "Un espacio confidencial para contar algo que está mal. Puede hacerlo de forma anónima: el sistema no guarda su nombre, su cédula ni ningún dato que lo identifique.",
        "quien": "Todo el personal. Solo lo leen las personas que Gerencia eligió.",
        "pasos": ["Cuente qué pasó. Marque «Enviar de forma anónima» si lo prefiere.", "Guarde el código de seguimiento: es la única forma de volver a ver su caso.",
                  "Con el código puede ver el estado y seguir conversando sin identificarse."],
        "funciones": [("Seguir un caso", "Buzón de quejas y denuncias → Consultar con mi código", "Escriba el código BZ-… que recibió.")]},
    "directorio": {
        "titulo": "Directorio y organigrama", "icono": "📇",
        "para_que": "Encuentre a cualquier compañero por nombre, área o cargo y escríbale por WhatsApp. También muestra quién reporta a quién.",
        "quien": "Todo el personal.",
        "pasos": ["Busque por nombre, cargo o área.", "Pulse WhatsApp, llamar o correo.", "Actualice su foto y su teléfono en «Mi perfil»."],
        "funciones": [("Organigrama", "Directorio y organigrama → Organigrama", "Se arma con el jefe directo de cada persona.")]},
    "okr": {
        "titulo": "Mis metas, indicadores y tareas", "icono": "🎯",
        "para_que": "Muestra sus objetivos, indicadores y tareas. Usted marca si cumplió y su director lo valida.",
        "quien": "Todo el personal. Los directores diseñan y evalúan.",
        "pasos": ["Revise sus tareas y objetivos del periodo.", "Marque «Cumplí» o «No cumplí» y deje un comentario.", "Vea su puntaje y la evaluación publicada."],
        "funciones": [("Marcar una tarea", "Mis metas, indicadores y tareas", "Botones «Cumplí» y «No cumplí» en cada tarea.")]},
    "equipo": {
        "titulo": "Mi equipo", "icono": "👥",
        "para_que": "Cree personas, edite sus datos y defina qué puede ver o editar cada una.",
        "quien": "Directores de área y Gerencia.",
        "pasos": ["Cree la persona con su cédula: el sistema le da una clave temporal.", "Asígnele permisos de Ver o Editar por módulo.",
                  "Si olvida su clave, Gerencia la restablece aquí."],
        "funciones": [("Restablecer una clave", "Mi equipo", "Gerencia o el usuario maestro generan una clave temporal.")]},
    "tablero": {
        "titulo": "Tablero ejecutivo", "icono": "📈",
        "para_que": "Cifras de la operación: galones, costo de combustible, vuelos, pasajeros y pago de tripulación.",
        "quien": "Gerencia y quienes tengan permiso.",
        "pasos": ["Elija el periodo.", "Use los filtros de avión, ruta y tipo de vuelo.", "Descargue lo que necesite en Excel."],
        "funciones": [("Comparar meses", "Tablero ejecutivo", "Evolución por mes y comparación con el año anterior.")]},
    "gerencia": {
        "titulo": "Gerencia y configuración", "icono": "🏛️",
        "para_que": "Revisión automática de errores, cierres, configuración del sistema, historial de cambios y copias de seguridad.",
        "quien": "Gerencia.",
        "pasos": ["En «Configuración» encienda o apague módulos y ajuste los valores del sistema.",
                  "En «Historial de cambios» puede encenderlo, borrarlo por fechas y recuperar de la papelera.",
                  "En «Sistema y copias» descargue una copia de seguridad."],
        "funciones": [("Historial de cambios (bitácora)", "Gerencia → Historial de cambios", "Encender, apagar, borrar por rango de fechas, recuperar de la papelera y vaciarla. Los días de papelera se pueden cambiar (30 por defecto)."),
                      ("Encender o apagar módulos", "Gerencia → Configuración → Módulos", "Un módulo apagado no aparece en el menú, pero conserva sus datos."),
                      ("Copias de seguridad", "Gerencia → Configuración → Sistema y copias", "Descargue la base completa o active la copia externa.")]},
    "oma": {
        "titulo": "OMA · Mantenimiento", "icono": "🔧",
        "para_que": "Reportes de mantenimiento, horas y ciclos de los aviones y sus documentos.",
        "quien": "Mantenimiento.", "pasos": ["Revise los reportes abiertos.", "Actualice horas y ciclos.", "Controle los documentos del avión."],
        "funciones": [("Documentos del avión", "OMA → Vencimientos de aeronaves", "Vencimientos de los documentos de cada avión.")]},
    "cuenta": {
        "titulo": "Mi perfil", "icono": "👤",
        "para_que": "Cambie su foto, su teléfono, su contraseña y el color de la aplicación (claro u oscuro).",
        "quien": "Todo el personal.",
        "pasos": ["Suba su foto y escriba su WhatsApp.", "Decida si sus compañeros pueden ver sus datos de contacto.", "Elija modo claro u oscuro."],
        "funciones": [("Modo oscuro", "Menú de la izquierda → Modo oscuro", "Cambia los colores para descansar la vista. Cada persona elige el suyo."),
                      ("Cambiar mi contraseña", "Mi perfil", "Mínimo 10 caracteres con mayúscula, minúscula, número y símbolo.")]},
    "ayuda": {
        "titulo": "Ayuda y MIA", "icono": "💬",
        "para_que": "Explica cada módulo y tiene a MIA, la asistente que le dice dónde está cada cosa.",
        "quien": "Todo el personal.", "pasos": ["Escriba su pregunta a MIA.", "O abra el módulo que quiere entender.", "Si no encuentra la respuesta, cree una PQRS."],
        "funciones": [("Preguntarle a MIA", "Ayuda y MIA", "Escriba su duda con sus palabras.")]},
}

# Palabras técnicas que no se pueden cambiar porque así vienen en los formatos oficiales
GLOSARIO = {
    "Tripadi": "Tripulante de la empresa que viaja como pasajero. No paga y se resta del total de pasajeros.",
    "NIBRA": "Niños en brazos (bebés). El manifiesto los cuenta aparte.",
    "NIMED": "Niños que ocupan silla.",
    "Exentos por tránsitos": "Pasajeros que continúan en el avión hacia otro destino y no pagan tasa.",
    "POD": "Compartimiento de carga externo, debajo del avión.",
    "Bodega ppal": "Bodega principal de carga del avión.",
    "MO-A3-013": "Código del formato del archivo que se envía a la Aerocivil.",
    "UTC": "Hora mundial. Es la hora de Colombia más 5 horas.",
    "Chárter": "Vuelo contratado. Su número es igual al número de la matrícula del avión.",
    "Horas bloque": "Tiempo total: desde que el avión se mueve hasta que se detiene.",
    "Horas vuelo": "Tiempo en el aire: del despegue al aterrizaje.",
}

ERRORES = {
    "Matrícula sin modelo": "Vaya a Operaciones → Bases de datos → Aviones y elija el modelo del avión.",
    "El número de vuelo no está en el catálogo": "Corrija el número en la tabla o agregue el vuelo en Operaciones → Bases de datos → Catálogo de vuelos.",
    "Falta el manifiesto de vuelo": "Suba el manifiesto en «Subir documentos de vuelo». Los pasajeros y la carga salen de ahí.",
    "Ruta sin tiempo fijo": "Escriba el tiempo manual del tramo o agregue la ruta en Contabilidad → Precios y fórmulas → Tiempo por ruta.",
    "El recibo ya está registrado": "Ese número de recibo ya existe para ese avión. Búsquelo en Contabilidad → Combustible.",
}

CONFIRMACION = "Revisé estos datos contra el documento y están correctos"


def titulo(clave: str) -> str:
    """'operaciones' → '🛫 Operaciones' (así aparece en el menú)."""
    m = MODULOS[clave]
    return f"{m['icono']} {m['titulo']}"


def texto_ayuda(claves: list[str]) -> str:
    """Toda la ayuda de los módulos indicados en texto corrido. Es lo único que recibe MIA."""
    partes = []
    for k in claves:
        m = MODULOS.get(k)
        if not m:
            continue
        partes.append(f"## {m['titulo']}\n{m['para_que']}\nQuién lo usa: {m['quien']}\nPasos: " + " | ".join(m["pasos"]))
        partes += [f"- {n}. Dónde: {d}. {t}" for n, d, t in m["funciones"]]
    partes.append("## Palabras técnicas\n" + "\n".join(f"- {k}: {v}" for k, v in GLOSARIO.items()))
    partes.append("## Mensajes de error\n" + "\n".join(f"- {k}: {v}" for k, v in ERRORES.items()))
    return "\n".join(partes)

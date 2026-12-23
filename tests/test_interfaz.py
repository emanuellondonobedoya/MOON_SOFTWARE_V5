# -*- coding: utf-8 -*-
"""Recorre cada módulo y sección de la aplicación con distintos perfiles y verifica que ninguno falle."""
import time
from pathlib import Path

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")
APP = str(Path(__file__).resolve().parent.parent / "app.py")

SECCIONES = {
    "contabilidad": ("cont_sec", ["⛽ Conciliación", "🧾 Facturas proveedor", "⏱️ Liquidación", "💲 Tarifas y fórmulas", "📒 Siigo",
                                  "🗂️ Soportes", "🔍 Auditoría IA", "📦 Consolidados", "📤 Respaldo"]),
    "operaciones": ("ops_sec", ["📄 Archivo plano", "🗓️ Itinerario", "🧾 Fichas y pasajeros", "⚖️ Peso y balance",
                                "🪪 Vencimientos tripulación", "💲 Tarifas", "🔍 Auditoría IA", "📦 Consolidados", "📤 Respaldo"]),
    "oma": ("oma_sec", ["🛠️ Ítems de mantenimiento", "⏲️ Horas, ciclos e inspecciones", "➕ Registrar ítem",
                        "🔩 Trazabilidad de componentes", "📑 Vencimientos de aeronaves"]),
    "gerencia": ("ger_sec", ["🏅 Desempeño en el sistema", "🛡️ Auditoría general IA", "🧩 Módulos encendidos",
                             "📦 Cierres y consolidados", "📜 Historial de cambios"]),
    "okr": ("okr_sec", ["🙋 Mis objetivos", "🛠️ Diseñar para mi equipo", "✅ Seguimiento y evaluación", "📊 Tablero de desempeño"]),
}
PARAM = ["👥 Usuarios, áreas y permisos", "✈️ Flota, modelos y aeropuertos", "🗺️ Vuelos y rutas (BD)", "💲 Tarifas y fórmulas",
         "🧾 Contable · Siigo", "🎯 OKR, áreas y vencimientos", "💾 Sistema, IA y respaldos"]


def _correr(base, usuario, estado):
    at = st_testing.AppTest.from_file(APP, default_timeout=180)
    at.session_state["usuario"] = base.enriquecer_usuario(usuario)
    at.session_state["ultimo_mov"] = time.time()
    for k, v in estado.items():
        at.session_state[k] = v
    at.run()
    return at


MODULOS_SIN_SECCION = ["inicio", "pilotos", "bolsa", "cxp", "licencias", "solicitudes", "compras", "buzon", "directorio",
                       "okr", "tablero", "equipo", "ayuda", "cuenta"]


def _casos():
    for nav, (clave, secs) in SECCIONES.items():
        for s in secs:
            yield nav, {clave: s}
    for s in PARAM:
        yield "gerencia", {"ger_sec": "⚙️ Parametrización", "par_sec": s}
    for nav in MODULOS_SIN_SECCION:
        yield nav, {}


@pytest.mark.parametrize("nav,estado", list(_casos()))
def test_gerencia_ve_todo_sin_errores(base, gerencia, nav, estado):
    g = base.obtener_usuario("1000000000")
    with base.conexion(True) as con:
        con.execute("UPDATE usuarios SET forzar_cambio_clave=0 WHERE cedula='1000000000'")
    at = _correr(base, {**g, "forzar_cambio_clave": 0}, {"nav": nav, **estado})
    assert not at.exception, [str(e.value)[:500] for e in at.exception]


def test_menu_respeta_permisos(base, equipo):
    com = base.obtener_usuario(equipo["comercial"]["cedula"])
    with base.conexion(True) as con:
        con.execute("UPDATE usuarios SET forzar_cambio_clave=0")
    at = _correr(base, com, {"nav": "contabilidad"})
    assert not at.exception
    opciones = at.sidebar.radio[0].options
    assert "💼 Contabilidad" not in opciones and "🎯 Mis metas y tareas" in opciones


@pytest.mark.parametrize("cedula_key", ["comercial", "auxiliar", "directora"])
@pytest.mark.parametrize("nav", MODULOS_SIN_SECCION)
def test_cada_modulo_sin_errores_para_cada_perfil(base, equipo, cedula_key, nav):
    """Ningún perfil debe ver un error al abrir un módulo que no le corresponde (el menú lo oculta) ni al que sí le corresponde."""
    usuario = base.obtener_usuario(equipo[cedula_key]["cedula"])
    with base.conexion(True) as con:
        con.execute("UPDATE usuarios SET forzar_cambio_clave=0")
    at = _correr(base, usuario, {"nav": nav})
    assert not at.exception, [str(e.value)[:500] for e in at.exception]


@pytest.mark.parametrize("seccion", PARAM)
def test_parametrizacion_maestro_sin_errores(base, seccion):
    """Las secciones de Parametrización solo las ve el usuario maestro: se prueban con su sesión."""
    maestro = base.enriquecer_usuario(base.usuario_maestro())
    at = _correr(base, maestro, {"nav": "gerencia", "ger_sec": "⚙️ Parametrización", "par_sec": seccion})
    assert not at.exception, [str(e.value)[:500] for e in at.exception]

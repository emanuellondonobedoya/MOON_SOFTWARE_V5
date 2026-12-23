# -*- coding: utf-8 -*-
"""
Moon Aerolínea · Núcleo Unificado de Operaciones, Contabilidad y Gobernanza · versión 5 (app.py)

Ejecutar:   streamlit run app.py
Secretos:   ANTHROPIC_API_KEY, GERENCIA_CEDULA, GERENCIA_PASSWORD, MASTER_CEDULA, MASTER_PASSWORD, MOON_DATA_DIR,
            BACKUP_S3_* y BACKUP_CLAVE_CIFRADO (respaldo externo), ANTHROPIC_MODEL (opcional).

Este archivo solo arma el menú y reparte cada pantalla a su módulo (mod_*.py). Cada módulo es un archivo aparte:
ver README.md, sección «Cómo agregar un módulo».
"""
from __future__ import annotations

import streamlit as st

import ui_styles as U  # noqa: E402

st.set_page_config(page_title="Moon Aerolínea", page_icon=U.favicon(), layout="wide", initial_sidebar_state="expanded")

import database as db  # noqa: E402
import datos_v5 as DV  # noqa: E402
import mod_ayuda as MAY  # noqa: E402
import mod_bolsa as MB  # noqa: E402
import mod_buzon as MZ  # noqa: E402
import mod_captura as MC  # noqa: E402
import mod_contabilidad as MCO  # noqa: E402
import mod_cxp as MX  # noqa: E402
import mod_gerencia as MG  # noqa: E402
import mod_licencias as ML  # noqa: E402
import mod_oma as MOMA  # noqa: E402
import mod_operaciones as MO  # noqa: E402
import mod_personas as MP  # noqa: E402
import mod_solicitudes as MS  # noqa: E402
import mod_tablero as MT  # noqa: E402
import rules_engine as R  # noqa: E402
import ui_comun as C  # noqa: E402
import ui_gestion as G  # noqa: E402
import ui_okr as O  # noqa: E402
import vision_ocr as V  # noqa: E402
import respaldo_externo as RX  # noqa: E402
from sesion import validar_sesion, vista_login  # noqa: E402
from ui_comun import mostrar_flash, ss  # noqa: E402

# clave → (etiqueta del menú, condición de acceso, función que dibuja la pantalla)
MODULOS = {
    "inicio": ("🏠 Inicio", lambda u: True, lambda u: modulo_inicio(u)),
    "pilotos": ("📤 Subir documentos de vuelo", lambda u: db.puede(u, "pilotos") or u["rol"] in ("OPERACIONES", "CONTABILIDAD"),
                lambda u: MC.modulo_pilotos(u)),
    "operaciones": ("🛫 Operaciones", lambda u: db.puede(u, "operaciones"), lambda u: MO.modulo_operaciones(u)),
    "contabilidad": ("💼 Contabilidad", lambda u: db.puede(u, "contabilidad"), lambda u: MCO.modulo_contabilidad(u)),
    "bolsa": ("⛽ Bolsa de combustible", lambda u: db.puede(u, "bolsa") and DV.modulo_activo("bolsa"), lambda u: MB.modulo_bolsa(u)),
    "cxp": ("🧾 Cuentas por pagar", lambda u: db.puede(u, "cxp") and DV.modulo_activo("cxp"), lambda u: MX.modulo_cxp(u)),
    "licencias": ("🪪 Licencias y cursos", lambda u: db.puede(u, "licencias") and DV.modulo_activo("licencias"),
                  lambda u: ML.modulo_licencias(u)),
    "solicitudes": ("📨 PQRS · Mis solicitudes", lambda u: DV.modulo_activo("solicitudes"), lambda u: MS.modulo_solicitudes(u, "PQRS")),
    "compras": ("🛒 Solicitar una compra", lambda u: DV.modulo_activo("compras"), lambda u: MS.modulo_solicitudes(u, "COMPRA")),
    "buzon": ("🔒 Buzón de quejas y denuncias", lambda u: DV.modulo_activo("buzon"), lambda u: MZ.modulo_buzon(u)),
    "directorio": ("📇 Directorio y organigrama", lambda u: True, lambda u: MP.modulo_directorio(u)),
    "oma": ("🔧 OMA · Mantenimiento", lambda u: db.puede(u, "oma") and DV.modulo_activo("oma"), lambda u: MOMA.modulo_oma(u)),
    "okr": ("🎯 Mis metas y tareas", lambda u: True, lambda u: O.modulo_okr(u)),
    "equipo": ("👥 Mi equipo", lambda u: bool(u.get("director") or u.get("maestro")), lambda u: G.modulo_equipo(u)),
    "tablero": ("📈 Tablero ejecutivo", lambda u: db.puede(u, "tablero"), lambda u: MT.modulo_tablero(u)),
    "gerencia": ("🏛️ Gerencia y configuración", lambda u: db.puede(u, "gerencia"), lambda u: MG.modulo_gerencia(u)),
    "ayuda": ("💬 Ayuda y MIA", lambda u: True, lambda u: MAY.modulo_ayuda(u)),
    "cuenta": ("👤 Mi perfil", lambda u: True, lambda u: MP.modulo_cuenta(u)),
}
INICIO_POR_ROL = {"PILOTO": "pilotos", "CONTABILIDAD": "contabilidad", "OPERACIONES": "operaciones", "OMA": "oma",
                  "GERENCIA": "tablero", "COLABORADOR": "okr"}


@st.cache_resource(show_spinner="Preparando la base de datos…")
def _arranque():
    info = db.init_db()
    RX.iniciar_programador()
    return info


try:
    _arranque()
except Exception as exc:  # pragma: no cover
    st.error(f"No se pudo inicializar la base de datos en {db.DATA_DIR}: {exc}")
    st.stop()


def _etiqueta_persona(u) -> str:
    if u.get("maestro"):
        return "Usuario maestro de los propietarios"
    cargo = R.texto(u.get("cargo")) or u["rol"].title()
    area = R.texto(u.get("area")).title()
    return cargo if not area or area.lower() in cargo.lower() else f"{cargo} · {area}"


def modulo_inicio(u):
    U.page_title(f"Hola, {u['nombre'].split(' ')[0]}", "Estos son los avisos que necesitan su atención hoy", "🏠")
    U.avisos(DV.avisos_para(u) or [("Todo al día. No hay avisos pendientes para usted.", "azul")])
    U.titulo("Mis módulos", "Entre a un módulo desde el menú de la izquierda o desde aquí.")
    U.accesos([(MODULOS[k][0].split(" ")[0], MODULOS[k][0][2:], "") for k, (_, cond, _f) in MODULOS.items()
               if k not in ("inicio", "cuenta", "ayuda") and cond(u)][:8])
    if db.puede(u, "oma") or db.puede(u, "operaciones"):
        U.titulo("Flota", "Semáforo de inspecciones.")
        p = db.params_dict()
        U.tarjetas_flota(db.df_aeronaves(), float(p.get("oma_umbral_amarillo_h") or 50), float(p.get("oma_umbral_rojo_h") or 10))


def barra_lateral(u, forzado=False):
    with st.sidebar:
        U.html(f'<div class="side-logo">{U.logo_img(172, negativo=U.tema() == "OSCURO")}</div>')
        U.html(f'<div class="side-user"><b>{U.e(u["nombre"])}</b><br><span class="r">{U.e(_etiqueta_persona(u))}'
               f'<br>C.C. {U.e(u["cedula"])}</span></div>')
        st.markdown("---")
        vista = None
        if not forzado:
            permitidos = [k for k, (_, cond, _f) in MODULOS.items() if cond(u)]
            if ss.get("nav") not in permitidos:
                inicio = INICIO_POR_ROL.get(u["rol"], "inicio")
                ss["nav"] = inicio if inicio in permitidos else "inicio"
            vista = st.radio("Menú", permitidos, format_func=lambda k: MODULOS[k][0], key="nav", label_visibility="collapsed")
            st.markdown("---")
        if st.button("Cerrar sesión", key="logout", width="stretch"):
            from sesion import cerrar_sesion
            cerrar_sesion()
            st.rerun()
    return vista


def main():
    u = validar_sesion()
    if not u:
        st.session_state["_tema"] = "CLARO"
        U.inject_css()
        vista_login()
        return
    st.session_state["_tema"] = "OSCURO" if u.get("tema") == "OSCURO" else "CLARO"
    U.inject_css()
    if u.get("forzar_cambio_clave") and not u.get("maestro"):
        barra_lateral(u, forzado=True)
        from sesion import vista_cambio_clave
        vista_cambio_clave(u, obligatorio=True)
        return
    vista = barra_lateral(u)
    mostrar_flash()
    MODULOS[vista][2](u)


main()

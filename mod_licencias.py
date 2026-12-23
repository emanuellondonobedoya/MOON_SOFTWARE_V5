# -*- coding: utf-8 -*-
"""
Moon Aerolínea · Licencias y cursos (mod_licencias.py)

Para qué sirve: controlar el vencimiento de licencias, certificados y cursos de todo el personal (de aire y de tierra).
Colores: negro = vencida · rojo = urgente · amarillo = próxima · verde = vigente. «Para hoy» trae a quién llamar, con WhatsApp.
"""
from __future__ import annotations


import pandas as pd
import streamlit as st

import database as db
import datos_v5 as DV
import exports as X
import rules_engine as R
import rules_v5 as RV
import ui_comun as C
import ui_styles as U
from ui_comun import XLSX, _tabla, flash, guardar_con_clausula

ORDEN_COLOR = ["VENCIDA", "URGENTE", "PRÓXIMA", "VIGENTE", "SIN FECHA"]


def modulo_licencias(u):
    U.encabezado("licencias")
    with C.permiso("licencias"):
        t1, t2, t3, t4 = st.tabs(["📋 Tablero y lista", "👥 Registrar curso en grupo", "➕ Registrar una persona", "📚 Catálogo y avisos"])
        with t1:
            _tablero(u)
        with t2:
            _en_grupo(u)
        with t3:
            _individual(u)
        with t4:
            _catalogo(u)


def _equipo_visible(u) -> set:
    if u.get("maestro") or db.puede(u, "licencias", R.EDITAR):
        return {r["cedula"] for r in db.consulta("SELECT cedula FROM usuarios WHERE activo=1")}
    equipo = {r["cedula"] for r in db.consulta("SELECT cedula FROM usuarios WHERE jefe_cedula=? AND activo=1", (u["cedula"],))}
    return {u["cedula"]} | equipo


def _tablero(u):
    lic = DV.df_licencias(_equipo_visible(u))
    if lic.empty:
        U.vacio("🪪", "Aún no hay licencias registradas", "Registre el catálogo en «Catálogo y avisos» y luego las personas.")
        return
    cuenta = lic["color"].value_counts()
    U.kpi_fila([{"label": "⚫ Vencidas", "value": f"{cuenta.get('VENCIDA', 0)}", "tono": "mal" if cuenta.get("VENCIDA", 0) else "bien"},
                {"label": "🔴 Urgentes", "value": f"{cuenta.get('URGENTE', 0)}", "tono": "mal" if cuenta.get("URGENTE", 0) else ""},
                {"label": "🟡 Próximas", "value": f"{cuenta.get('PRÓXIMA', 0)}", "tono": "alerta" if cuenta.get("PRÓXIMA", 0) else ""},
                {"label": "🟢 Vigentes", "value": f"{cuenta.get('VIGENTE', 0)}", "tono": "bien"}])
    U.titulo("Para hoy", "Vencidas y urgentes, de menor a mayor plazo. El botón abre WhatsApp con la persona.")
    hoy = lic[lic["color"].isin(["VENCIDA", "URGENTE"])].sort_values("dias")
    if hoy.empty:
        st.caption("Nadie con licencias vencidas o urgentes.")
    for r in hoy.head(30).itertuples():
        c1, c2, c3 = st.columns([3, 2, 1])
        c1.markdown(f"**{r.nombre or r.cedula}** · {r.licencia}")
        c2.caption(f"{'Venció' if r.color == 'VENCIDA' else 'Vence'} {r.fecha_vencimiento} · {r.dias} día(s)")
        link = RV.enlace_whatsapp(r.whatsapp) if R.texto(r.whatsapp) else None
        if link:
            c3.link_button("💬", link)
    U.titulo("Lista completa")
    f1, f2 = st.columns(2)
    lics = sorted(lic["licencia"].dropna().unique())
    filtro_lic = f1.multiselect("Licencia o curso", lics, key="lic_f_lic")
    filtro_col = f2.multiselect("Color", ORDEN_COLOR, key="lic_f_col")
    v = lic.copy()
    if filtro_lic:
        v = v[v["licencia"].isin(filtro_lic)]
    if filtro_col:
        v = v[v["color"].isin(filtro_col)]
    tabla = pd.DataFrame({"ESTADO": v["color"].map(lambda c: f"{ {'VENCIDA': '⚫', 'URGENTE': '🔴', 'PRÓXIMA': '🟡', 'VIGENTE': '🟢'}.get(c, '⚪')} {c}"),
                          "PERSONA": v["nombre"], "CÉDULA": v["cedula"], "ÁREA": v["area"], "LICENCIA O CURSO": v["licencia"],
                          "REALIZADO": v["fecha_realizacion"], "VENCE": v["fecha_vencimiento"], "DÍAS": v["dias"]})
    _tabla(tabla, hide_index=True, width="stretch", height=420,
           column_config={"VENCE": st.column_config.DateColumn(format="DD/MM/YYYY"), "REALIZADO": st.column_config.DateColumn(format="DD/MM/YYYY")})
    st.download_button("⬇️ Descargar lista (Excel con colores)", X.excel_licencias(tabla, "ESTADO"), "Moon_Licencias_y_cursos.xlsx", XLSX,
                       key="lic_dl")


def _en_grupo(u):
    if not C.puede_editar():
        C.aviso_solo_lectura()
        return
    cat = db.consulta("SELECT * FROM catalogo_licencias WHERE activo=1 ORDER BY nombre")
    if not cat:
        st.info("Primero cree el curso o la licencia en «Catálogo y avisos».")
        return
    nombres = {c["id"]: c["nombre"] for c in cat}
    c1, c2 = st.columns(2)
    lid = c1.selectbox("Curso o licencia", list(nombres), format_func=nombres.get, key="lic_g_lic")
    fr = c2.date_input("Fecha de realización", db.hoy(), key="lic_g_fr", format="DD/MM/YYYY")
    c3, c4 = st.columns(2)
    fv = c3.date_input("Fecha de vencimiento (opcional)", None, key="lic_g_fv", format="DD/MM/YYYY",
                       help="En blanco = se calcula con la vigencia del catálogo.")
    numero = c4.text_input("Número del documento (opcional)", key="lic_g_num")
    cedulas_txt = st.text_area("Pegue las cédulas (una por línea, o separadas por coma o espacio)", height=120, key="lic_g_ced")
    cedulas = RV.separar_cedulas(cedulas_txt)
    if cedulas:
        pers = DV.personas_por_cedula(cedulas)
        filas = []
        for c in cedulas:
            p = pers.get(c)
            estado = "✖ no existe en personas" if not p else ("⚠ ya tenía esta licencia (será renovación)"
                                                             if db.consulta("SELECT 1 FROM licencias_personal WHERE cedula=? AND licencia_id=? AND vigente=1 AND activo=1", (c, int(lid))) else "✔ lista para guardar")
            filas.append({"CÉDULA": c, "NOMBRE": p["nombre"] if p else "—", "ESTADO": estado})
        st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch")
        validas = [c for c in cedulas if c in pers]
        st.caption(f"{len(validas)} de {len(cedulas)} cédula(s) se guardarán. Las que no existen se pueden crear en «Mi equipo».")
    else:
        validas = []
    pulsado, motivo = guardar_con_clausula(u, "lic_g", f"Guardar para {len(validas)} persona(s)", extra_ok=bool(validas))
    if pulsado:
        n, ren = DV.registrar_licencias(validas, lid, fr, fv, u, numero, None, None)
        flash(f"{n} registro(s) guardados. {ren} renovación(es): el registro anterior queda en el historial.")
        st.rerun()


def _individual(u):
    if not C.puede_editar():
        C.aviso_solo_lectura()
        return
    cat = db.consulta("SELECT * FROM catalogo_licencias WHERE activo=1 ORDER BY nombre")
    per = db.consulta("SELECT cedula, nombre FROM usuarios WHERE activo=1 ORDER BY nombre")
    if not cat or not per:
        st.info("Necesita al menos una licencia en el catálogo y una persona activa.")
        return
    c1, c2 = st.columns(2)
    ced = c1.selectbox("Persona", [p["cedula"] for p in per], format_func=lambda c: next(p["nombre"] for p in per if p["cedula"] == c), key="lic_i_per")
    lid = c2.selectbox("Curso o licencia", [c["id"] for c in cat], format_func=lambda i: next(c["nombre"] for c in cat if c["id"] == i), key="lic_i_lic")
    c3, c4 = st.columns(2)
    fr = c3.date_input("Fecha de realización", db.hoy(), key="lic_i_fr", format="DD/MM/YYYY")
    fv = c4.date_input("Fecha de vencimiento (opcional)", None, key="lic_i_fv", format="DD/MM/YYYY")
    pulsado, motivo = guardar_con_clausula(u, "lic_i", "Guardar licencia", motivo=False)
    if pulsado:
        n, ren = DV.registrar_licencias([ced], lid, fr, fv, u)
        flash(f"Guardado. {'Se renovó: el anterior queda en el historial.' if ren else ''}")
        st.rerun()


def _catalogo(u):
    U.titulo("Catálogo de licencias y cursos", "Los días de aviso: si la persona no tiene, se usa el del curso y, si tampoco, el general.")
    C.editor_gestion(db.df_gestion("catalogo_licencias"), tabla="catalogo_licencias", key="lic_cat", usuario=u, modulo="OPERACIONES",
                     columnas=[("NOMBRE", "nombre", "texto"), ("TIPO", "tipo", "texto", None, "Licencia, certificado, curso…"),
                               ("APLICA A", "aplica_a", "texto", None, "Pilotos, cabina, tierra, todos…"),
                               ("ENTIDAD EMISORA", "entidad_emisora", "texto"), ("VIGENCIA (MESES)", "vigencia_meses", "entero"),
                               ("DÍAS DE AVISO", "dias_aviso", "entero"), ("CRÍTICO PARA VOLAR", "critico_para_volar", "bool")])
    dias = st.columns(2)
    p = db.params_dict()
    nuevo_aviso = dias[0].text_input("Días de aviso general", str(p.get("dias_aviso_licencias") or 30), key="lic_aviso")
    nuevo_pre = dias[1].text_input("Días del amarillo (antes del aviso)", str(p.get("dias_preaviso_licencias") or 30), key="lic_pre")
    if (nuevo_aviso, nuevo_pre) != (str(p.get("dias_aviso_licencias") or 30), str(p.get("dias_preaviso_licencias") or 30)):
        pulsado, motivo = guardar_con_clausula(u, "lic_av", "Guardar días de aviso")
        if pulsado:
            db.set_param("dias_aviso_licencias", nuevo_aviso, u, motivo, "OPERACIONES")
            db.set_param("dias_preaviso_licencias", nuevo_pre, u, motivo, "OPERACIONES")
            flash("Días de aviso guardados.")
            st.rerun()

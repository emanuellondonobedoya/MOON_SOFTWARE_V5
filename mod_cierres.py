# -*- coding: utf-8 -*-
"""
Moon Aerolínea · Cierres y revisión automática (mod_cierres.py)

Para qué sirve: cierres del día, del mes y del año (se descargan en Excel y congelan el periodo) y la revisión automática de
errores de cada área. Lo usan Contabilidad, Operaciones y Gerencia.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import audit_ai as A
import database as db
import exports as X
import lector_pdf as PDF
import rules_engine as R
import rules_v5 as RV
import textos as TX
import ui_comun as C
import ui_gestion as G
import ui_okr as O
import ui_styles as U
import vision_ocr as V
from ui_comun import (XLSX, _editor, _tabla, a_numero, a_objeto, bloque_eliminar, editor_auditado, flash,
                      guardar_con_clausula, limites_mes, mostrar_flash, rango_fechas, selector_mes, ss, visor)
import mod_captura as MC



def render_consolidados(area: str, usuario: dict, key: str):
    es_ger = usuario["rol"] == "GERENCIA"
    nivel = st.segmented_control("Nivel", ["📅 Diario", "📆 Histórico mensual", "🗓️ Histórico anual"], default="📅 Diario",
                                 key=f"{key}_nivel", required=True, label_visibility="collapsed")
    if nivel == "📅 Diario":
        c1, c2 = st.columns([1, 2])
        fecha = c1.date_input("Día", db.hoy() - timedelta(days=1), max_value=db.hoy(), key=f"{key}_dia", format="DD/MM/YYYY")
        estado = db.estado_dia(area, fecha)
        with c2:
            U.chips([(estado.replace("_", " "), "ok" if estado != "ABIERTO" else "warn"), (area, "navy")])
        hojas, meta = db.obtener_consolidado("DIARIO", area, fecha.isoformat())
        if estado == "ABIERTO" or hojas is None:
            hojas, meta = db.snapshot_area(area, fecha.isoformat(), fecha.isoformat()), None
            st.caption("Vista en vivo: el día sigue ABIERTO y puede cambiar.")
        else:
            st.caption(f"Instantánea congelada el {meta.get('fecha_cierre')} por {meta.get('cerrado_por_nombre')} · "
                       f"integridad {'verificada ✅' if meta.get('integro') else '⚠️ NO coincide'}")
        U.kpi_fila([{"label": n, "value": f"{len(df):,}"} for n, df in hojas.items()])
        st.download_button("⬇️ Descargar consolidado diario", X.excel_consolidado("DIARIO", area, fecha.isoformat(), hojas, meta, usuario),
                           X.nombre_consolidado("DIARIO", area, fecha.isoformat()), XLSX, key=f"{key}_dl_d", width="stretch")
        if estado == "ABIERTO":
            pulsado, _ = guardar_con_clausula(usuario, f"{key}_cd_{fecha}", f"🔒 Cerrar el día {fecha:%d/%m/%Y}", motivo=False)
            if pulsado:
                ok, msg = db.cerrar_dia(area, fecha, usuario)
                flash(msg if ok else "", [] if ok else [msg])
                st.rerun()
        elif estado == "CERRADO_DIARIO" and es_ger:
            with st.expander("🔓 Reabrir el día (solo Gerencia)"):
                pulsado, motivo = guardar_con_clausula(usuario, f"{key}_rd_{fecha}", "Reabrir día", tipo="secondary")
                if pulsado:
                    ok, msg = db.reabrir_dia(area, fecha, usuario, motivo)
                    flash(msg if ok else "", [] if ok else [msg])
                    st.rerun()
    elif nivel == "📆 Histórico mensual":
        periodo = selector_mes(f"{key}_mes")
        cerrado = db.periodo_mensual_cerrado(area, periodo)
        dias = db.dias_con_datos(area, periodo)
        estados = pd.DataFrame([{"DÍA": d, "ESTADO": db.estado_dia(area, d)} for d in dias])
        c1, c2, c3 = st.columns(3)
        with c1:
            U.kpi("Estado del mes", "CERRADO" if cerrado else "ABIERTO", tono="bien" if cerrado else "alerta")
        with c2:
            U.kpi("Días con datos", f"{len(dias)}")
        with c3:
            U.kpi("Días abiertos", f"{int((estados['ESTADO'] == 'ABIERTO').sum()) if not estados.empty else 0}")
        if not estados.empty:
            with st.expander("Estado por día"):
                _tabla(estados, hide_index=True, width="stretch")
        hojas, meta = db.obtener_consolidado("MENSUAL", area, periodo)
        if not cerrado or hojas is None:
            ini, fin = limites_mes(periodo)
            hojas, meta = db.snapshot_area(area, ini.isoformat(), fin.isoformat(), incluir_liquidacion=(area == "CONTABILIDAD")), None
            st.caption("Vista en vivo del mes (aún no congelada).")
        st.download_button("⬇️ Descargar histórico mensual", X.excel_consolidado("MENSUAL", area, periodo, hojas, meta, usuario),
                           X.nombre_consolidado("MENSUAL", area, periodo), XLSX, key=f"{key}_dl_m", width="stretch")
        if not cerrado:
            abiertos = int((estados["ESTADO"] == "ABIERTO").sum()) if not estados.empty else 0
            if abiertos:
                st.info(f"Al cerrar el mes se cerrarán también {abiertos} día(s) que siguen abiertos.")
            pulsado, _ = guardar_con_clausula(usuario, f"{key}_cm_{periodo}", f"🔒 Congelar cierre mensual {periodo}", motivo=False)
            if pulsado:
                with st.spinner("Congelando el mes…"):
                    ok, msg = db.cerrar_mes(area, periodo, usuario)
                flash(msg if ok else "", [] if ok else [msg])
                st.rerun()
        elif es_ger:
            with st.expander("🔓 Reabrir el mes (solo Gerencia)"):
                pulsado, motivo = guardar_con_clausula(usuario, f"{key}_rm_{periodo}", "Reabrir mes", tipo="secondary")
                if pulsado:
                    ok, msg = db.reabrir_mes(area, periodo, usuario, motivo)
                    flash(msg if ok else "", [] if ok else [msg])
                    st.rerun()
    else:
        anio = st.selectbox("Año", [str(db.hoy().year - i) for i in range(6)], key=f"{key}_anio")
        hojas, meta = db.obtener_consolidado("ANUAL", area, anio)
        if hojas is None:
            U.vacio("🗓️", "Sin meses congelados en este año", "El histórico anual se alimenta automáticamente con cada cierre mensual.")
            return
        meses = json.loads(meta.get("meses_incluidos") or "[]")
        U.chips([(meta.get("estado", ""), "ok" if meta.get("estado") == "CERRADO_ANUAL" else "info")] +
                [(m, "navy") for m in meses])
        U.kpi_fila([{"label": n, "value": f"{len(df):,}"} for n, df in hojas.items()])
        st.download_button("⬇️ Descargar histórico anual", X.excel_consolidado("ANUAL", area, anio, hojas, meta, usuario),
                           X.nombre_consolidado("ANUAL", area, anio), XLSX, key=f"{key}_dl_a", width="stretch")
        if es_ger and meta.get("estado") != "CERRADO_ANUAL":
            pulsado, _ = guardar_con_clausula(usuario, f"{key}_ca_{anio}", f"🔒 Cierre anual {anio}", motivo=False)
            if pulsado:
                ok, msg = db.cerrar_anio(area, anio, usuario)
                flash(msg if ok else "", [] if ok else [msg])
                st.rerun()
    with st.expander("Historial de cierres"):
        for niv in ("DIARIO", "MENSUAL", "ANUAL"):
            df = db.df_consolidados(niv, area)
            if not df.empty:
                st.markdown(f"**{niv.title()}**")
                _tabla(df.drop(columns=["resumen"], errors="ignore"), hide_index=True, width="stretch")


def render_auditoria_area(area: str, usuario: dict, key: str):
    etiqueta = {"CONTABILIDAD": "🔍 Auditar Área Contable con IA", "OPERACIONES": "🔍 Auditar Área de Operaciones con IA"}[area]
    st.caption("Revisa únicamente los datos y soportes de su área. No incluye evaluaciones de desempeño de empleados.")
    desde, hasta = rango_fechas(f"{key}_rg")
    if C.puede_editar() and st.button(etiqueta, type="primary", key=f"{key}_run"):
        with st.spinner("Auditando…"):
            ss[f"{key}_res"] = A.ejecutar_auditoria(area, desde, hasta, usuario)
            ss[f"{key}_res"]["rango"] = (desde, hasta)
    res = ss.get(f"{key}_res")
    if not res:
        U.vacio("🛡️", "Ejecute la auditoría del periodo", "Se revisan diferencias, duplicados, celdas pendientes y documentos faltantes.")
        return
    h = res["hallazgos"]
    cuenta = h["SEVERIDAD"].value_counts() if not h.empty else {}
    U.kpi_fila([{"label": "Hallazgos", "value": f"{len(h)}"},
                {"label": "Altos", "value": f"{cuenta.get('Alta', 0)}", "tono": "mal" if cuenta.get("Alta", 0) else "bien"},
                {"label": "Medios", "value": f"{cuenta.get('Media', 0)}", "tono": "alerta" if cuenta.get("Media", 0) else ""},
                {"label": "Bajos", "value": f"{cuenta.get('Baja', 0)}"}])
    with st.container(border=True):
        st.markdown("**Informe" + (" (IA)" if res["uso_ia"] else " automático") + "**")
        st.text(res["resumen"])
    if h.empty:
        st.success("Sin hallazgos en el periodo.")
        return
    vista = h.drop(columns=["RESPONSABLE_CEDULA", "RESPONSABLE_NOMBRE", "ULTIMO_EDITOR_CEDULA", "ULTIMO_EDITOR_NOMBRE"], errors="ignore")
    sev = st.segmented_control("Severidad", ["Todos", "Alta", "Media", "Baja"], default="Todos", key=f"{key}_sev", required=True)
    if sev != "Todos":
        vista = vista[vista["SEVERIDAD"] == sev]
    _tabla(vista, hide_index=True, width="stretch", height=380)
    d, hh = res["rango"]
    st.download_button("⬇️ Descargar informe de auditoría", X.excel_auditoria(area, d, hh, vista, pd.DataFrame(), res["resumen"], usuario),
                       f"Moon_Auditoria_{area}_{d:%Y%m%d}_{hh:%Y%m%d}.xlsx", XLSX, key=f"{key}_dl")

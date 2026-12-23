# -*- coding: utf-8 -*-
"""
Moon Aerolínea · Tablero ejecutivo (mod_tablero.py)

Para qué sirve: cifras de combustible, vuelos, pasajeros y pago de tripulación. Solo para quienes tienen el permiso «Tablero».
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
import mod_cierres as MCI



def _filtrar_vuelos(dv: pd.DataFrame, filtros: dict) -> pd.DataFrame:
    for col, vals in filtros.items():
        if vals and col in dv:
            dv = dv[dv[col].isin(vals)]
    return dv


def _evolucion(dv, dc, metrica):
    if metrica == "Costo combustible":
        if dc.empty or dc["VALOR_TOTAL"].notna().sum() == 0:
            return None
        g = dc.groupby("MES", as_index=False)["VALOR_TOTAL"].sum().rename(columns={"VALOR_TOTAL": "VALOR"})
    else:
        col = {"Galones": "GAL", "Vuelos": "VUELOS", "Pasajeros": "PAX"}[metrica]
        if dv.empty:
            return None
        g = dv.groupby("MES", as_index=False)[col].sum().rename(columns={col: "VALOR"})
    fig = px.bar(g, x="MES", y="VALOR", text="VALOR", title=f"Evolución intermensual · {metrica}", color_discrete_sequence=[U.SERIE])
    fig.update_traces(texttemplate="%{text:,.0f}", textposition="outside", cliponaxis=False)
    fig.update_xaxes(title=None, type="category")
    fig.update_yaxes(title=None)
    fig = U.estilo(fig, 360)
    fig.update_layout(bargap=U.proporcion_barras(len(g)))
    return fig


def _interanual(dv_all, dc_all, metrica):
    if metrica == "Costo combustible":
        if dc_all.empty:
            return None
        g = dc_all.groupby(["ANIO", "MES_NUM"], as_index=False)["VALOR_TOTAL"].sum().rename(columns={"VALOR_TOTAL": "VALOR"})
    else:
        col = {"Galones": "GAL", "Vuelos": "VUELOS", "Pasajeros": "PAX"}[metrica]
        if dv_all.empty:
            return None
        g = dv_all.groupby(["ANIO", "MES_NUM"], as_index=False)[col].sum().rename(columns={col: "VALOR"})
    if len(g) < 2:
        return None
    g["MES"] = g["MES_NUM"].map(lambda m: R.MESES_ES[int(m)][:3])
    fig = px.line(g.sort_values("MES_NUM"), x="MES", y="VALOR", color="ANIO", markers=True, title=f"Comparativo interanual · {metrica}",
                  color_discrete_sequence=U.PALETA)
    fig.update_xaxes(title=None, categoryorder="array", categoryarray=[R.MESES_ES[i][:3] for i in range(1, 13)])
    fig.update_yaxes(title=None)
    return U.estilo(fig, 360)


def modulo_tablero(u):
    C.requiere("tablero")
    U.page_title("Tablero ejecutivo", "Combustible, operación comercial y financiero de tripulación", "📈")
    st.caption("🔒 Cifras sensibles: solo personas con el permiso «Tablero ejecutivo».")
    with C.permiso("tablero"):
        tab_dashboard(u)


@st.cache_data(show_spinner=False, ttl=900, max_entries=48)
def _ds_vuelos(desde, hasta, _version):
    return db.dataset_vuelos(desde, hasta)


@st.cache_data(show_spinner=False, ttl=900, max_entries=48)
def _ds_combustible(desde, hasta, _version):
    return db.dataset_combustible(desde, hasta)


def tab_dashboard(u):
    desde, hasta = rango_fechas("dash_rg", defecto="Mes", opciones=("7 días", "30 días", "Mes", "Año", "Histórico completo", "Personalizado"))
    ver = db.version_datos()   # la caché se invalida sola cuando cambia cualquier dato
    dv0 = _ds_vuelos(desde, hasta, ver)
    dc0 = _ds_combustible(desde, hasta, ver)
    if dv0.empty and dc0.empty:
        U.vacio("📈", "Sin datos en el periodo", "Importe la plantilla MO-A3-013 en Operaciones o registre soportes para alimentar el tablero.")
        return
    with st.container(border=True):
        f = st.columns(6)
        opciones = lambda c: sorted(dv0[c].dropna().unique()) if not dv0.empty and c in dv0 else []
        filtros = {"MODELO": f[0].multiselect("Modelo de avión", placeholder="Seleccione…", options=opciones("MODELO"), key="df_mod"),
                   "MATRICULA": f[1].multiselect("Matrícula", placeholder="Seleccione…", options=opciones("MATRICULA"), key="df_mat"),
                   "TIPO_VUELO": f[2].multiselect("Tipo de vuelo", placeholder="Seleccione…", options=opciones("TIPO_VUELO"), key="df_tipo"),
                   "RUTA": f[3].multiselect("Ruta", placeholder="Seleccione…", options=opciones("RUTA"), key="df_ruta"),
                   "ORIGEN": f[4].multiselect("Aeropuerto / base", placeholder="Seleccione…", options=opciones("ORIGEN"), key="df_base"),
                   "PILOTO": f[5].multiselect("Piloto", placeholder="Seleccione…", options=opciones("PILOTO"), key="df_pil")}
    dv = _filtrar_vuelos(dv0, filtros)
    dc = dc0.copy()
    if not dc.empty:
        if filtros["MATRICULA"]:
            dc = dc[dc["MATRICULA"].isin(filtros["MATRICULA"])]
        if filtros["ORIGEN"]:
            dc = dc[dc["ESTACION"].isin(filtros["ORIGEN"])]
        if filtros["PILOTO"]:
            dc = dc[dc["PILOTO"].isin(filtros["PILOTO"])]
    valorizados = dc[dc["VALOR_TOTAL"].notna()] if not dc.empty else dc
    precio = R.safe_div(valorizados["VALOR_TOTAL"].sum(), valorizados["GALONES"].sum(), None) if not valorizados.empty else None
    vuelos = len(dv)
    pax = dv["PAX"].sum() if not dv.empty else 0
    sillas = dv["SILLAS"].sum() if not dv.empty else 0
    ocup = R.safe_div(pax, sillas, None)
    gal = dv["GAL"].sum() if not dv.empty else 0
    costo = dc["VALOR_TOTAL"].sum(min_count=1) if not dc.empty else None
    horas = dv["MIN_BLOQUE"].sum() / 60 if not dv.empty else 0
    cop_pax = R.safe_div(gal * precio, pax, None) if precio else None

    previo = None
    if (hasta - desde).days < 3000:
        dias = (hasta - desde).days + 1
        previo = _filtrar_vuelos(_ds_vuelos(desde - timedelta(days=dias), desde - timedelta(days=1), ver), filtros)
    var = (lambda a, b: (a - b) / b * 100 if b else None)
    U.kpi_fila([{"label": "Vuelos", "value": f"{vuelos:,}", "delta": var(vuelos, len(previo)) if previo is not None else None},
                {"label": "Pasajeros a bordo", "value": U.num(pax), "delta": var(pax, previo["PAX"].sum()) if previo is not None and not previo.empty else None},
                {"label": "Factor de ocupación", "value": f"{U.num(ocup * 100, 1)} %" if ocup is not None else "—", "tono": "oro"},
                {"label": "Horas bloque", "value": U.num(horas, 1)}])
    U.kpi_fila([{"label": "Galones (real o estándar)", "value": U.num(gal, 0),
                 "delta": var(gal, previo["GAL"].sum()) if previo is not None and not previo.empty else None},
                {"label": "Costo combustible facturado", "value": U.cop(costo)},
                {"label": "Precio efectivo", "value": f"{U.cop(precio)}/gal" if precio else "Sin precios",
                 "nota": None if precio else "Valorice tiquetes en Contabilidad"},
                {"label": "Costo combustible por pasajero", "value": U.cop(cop_pax) if cop_pax else "—", "nota": "galones × precio efectivo ÷ pax"}])

    U.titulo("Evolución histórica")
    metrica = st.segmented_control("Métrica", ["Galones", "Costo combustible", "Vuelos", "Pasajeros"], default="Galones", key="dash_met",
                                   required=True, label_visibility="collapsed")
    # Históricos acotados: 24 meses para la evolución y 3 años calendario para el comparativo interanual
    ini_hist = date(hasta.year - 2, 1, 1)
    dv_all = _filtrar_vuelos(_ds_vuelos(ini_hist, hasta, ver), filtros)
    dc_all = _ds_combustible(ini_hist, hasta, ver)
    ini_24 = (hasta.replace(day=1) - timedelta(days=700)).replace(day=1)
    dv_24 = dv_all[dv_all["FECHA"].dt.date >= ini_24] if not dv_all.empty else dv_all
    dc_24 = dc_all[dc_all["FECHA"].dt.date >= ini_24] if not dc_all.empty else dc_all
    g1, g2 = st.columns(2)
    with g1:
        U.mostrar(_evolucion(dv_24 if (hasta - desde).days > 60 else dv, dc_24 if (hasta - desde).days > 60 else dc, metrica),
                  "Sin datos para la métrica.", key="g_evo")
    with g2:
        U.mostrar(_interanual(dv_all, dc_all, metrica), "Se necesitan datos de más de un año para comparar.", key="g_inter")

    U.titulo("Combustible")
    g1, g2 = st.columns(2)
    with g1:
        U.mostrar(U.barras_h(dv[dv["PILOTO"] != "SIN DATO"] if not dv.empty else dv, "PILOTO", "GAL", "Pilotos que más combustible consumen (gal)",
                             ",.0f"), "Requiere libros de vuelo con piloto identificado.", key="g_pil")
    with g2:
        rv = dv.dropna(subset=["GAL_REAL", "GAL_ESTANDAR"]) if not dv.empty else dv
        fig = None
        if not rv.empty:
            g = rv.groupby("RUTA", as_index=False)[["GAL_REAL", "GAL_ESTANDAR"]].sum().nlargest(12, "GAL_ESTANDAR")
            g = g.melt(id_vars="RUTA", var_name="TIPO", value_name="GALONES").replace({"GAL_REAL": "Real (libro)", "GAL_ESTANDAR": "Estándar (BD)"})
            fig = U.estilo(px.bar(g, x="RUTA", y="GALONES", color="TIPO", barmode="group", title="Consumo real vs. estándar por ruta",
                                  color_discrete_sequence=[U.PALETA[0], U.PALETA[1]]))
        U.mostrar(fig, "Requiere libros de vuelo con libras usadas y factor lbs/gal del modelo.", key="g_real")
    g1, g2 = st.columns(2)
    with g1:
        fig = None
        if not dv.empty and dv["MIN_VUELO"].sum() > 0:
            g = dv.groupby(["MATRICULA", "MODELO"], as_index=False).agg(GAL=("GAL", "sum"), MIN=("MIN_VUELO", "sum"))
            g = g[g["MIN"] > 0]
            g["GAL/H"] = g["GAL"] / (g["MIN"] / 60)
            fig = px.bar(g.sort_values("GAL/H"), x="GAL/H", y="MATRICULA", color="MODELO", orientation="h", text="GAL/H",
                         title="Eficiencia: galones por hora de vuelo", color_discrete_sequence=U.PALETA)
            fig.update_traces(texttemplate="%{text:,.1f}", textposition="outside", cliponaxis=False)
            fig = U.estilo(fig)
        U.mostrar(fig, key="g_efi")
    with g2:
        fig = None
        if not valorizados.empty:
            g = valorizados.groupby("ESTACION", as_index=False).agg(V=("VALOR_TOTAL", "sum"), G=("GALONES", "sum"))
            g = g[g["G"] > 0]
            g["COP/GAL"] = g["V"] / g["G"]
            fig = px.bar(g.sort_values("COP/GAL"), x="COP/GAL", y="ESTACION", orientation="h", text="COP/GAL",
                         title="Precio efectivo COP/gal por estación", color_discrete_sequence=[U.SERIE])
            fig.update_traces(texttemplate="$ %{text:,.0f}", textposition="outside", cliponaxis=False)
            fig = U.estilo(fig)
        U.mostrar(fig, "Valorice tiquetes en Contabilidad para ver precios por estación.", key="g_precio")

    U.titulo("Comercial y ocupación")
    dim = st.segmented_control("Pasajeros por", ["RUTA", "MATRICULA", "PILOTO"], default="RUTA", key="dash_dim", required=True,
                               format_func=lambda x: {"RUTA": "Ruta", "MATRICULA": "Aeronave", "PILOTO": "Piloto"}[x])
    g1, g2 = st.columns(2)
    with g1:
        base = dv[dv[dim] != "SIN DATO"] if not dv.empty else dv
        U.mostrar(U.barras_h(base, dim, "PAX", f"Pasajeros a bordo por {dim.lower()}", ",.0f", top=15), key="g_pax")
    with g2:
        fig = None
        if not dv.empty and dv["SILLAS"].sum() > 0:
            g = dv.groupby(["RUTA", "TIPO_VUELO"], as_index=False).agg(PAX=("PAX", "sum"), SILLAS=("SILLAS", "sum"), V=("VUELOS", "sum"))
            g = g[g["SILLAS"] > 0]
            top = g.groupby("RUTA")["V"].sum().nlargest(14).index
            g = g[g["RUTA"].isin(top)]
            g["OCUPACIÓN %"] = g["PAX"] / g["SILLAS"] * 100
            fig = px.bar(g, x="RUTA", y="OCUPACIÓN %", color="TIPO_VUELO", barmode="group", title="Factor de ocupación por ruta y tipo de vuelo",
                         color_discrete_map={"R": U.PALETA[0], "A": U.PALETA[2], "C": U.PALETA[1]})
            fig.update_yaxes(ticksuffix=" %")
            fig = U.estilo(fig)
        U.mostrar(fig, key="g_ocup")
    g1, g2 = st.columns(2)
    with g1:
        fig = None
        if not dv.empty and dv["CARGA_OFRECIDA"].sum() > 0:
            g = dv.groupby("RUTA", as_index=False).agg(C=("CARGA_BORDO", "sum"), O=("CARGA_OFRECIDA", "sum"))
            g = g[g["O"] > 0]
            g["APROVECHAMIENTO %"] = g["C"] / g["O"] * 100
            g = g.nlargest(14, "APROVECHAMIENTO %").sort_values("APROVECHAMIENTO %")
            fig = px.bar(g, x="APROVECHAMIENTO %", y="RUTA", orientation="h", text="APROVECHAMIENTO %", title="Aprovechamiento de carga (%)",
                         color_discrete_sequence=[U.SERIE])
            fig.update_traces(texttemplate="%{text:.1f} %", textposition="outside", cliponaxis=False)
            fig = U.estilo(fig)
        U.mostrar(fig, key="g_carga")
    with g2:
        fig = None
        if precio and not dv.empty:
            g = dv.groupby("RUTA", as_index=False).agg(GAL=("GAL", "sum"), PAX=("PAX", "sum"))
            g = g[g["PAX"] > 0]
            g["COP/PAX"] = g["GAL"] * precio / g["PAX"]
            g = g.nlargest(14, "COP/PAX").sort_values("COP/PAX")
            fig = px.bar(g, x="COP/PAX", y="RUTA", orientation="h", text="COP/PAX", title="Costo de combustible por pasajero (COP/pax)",
                         color_discrete_sequence=[U.SERIE])
            fig.update_traces(texttemplate="$ %{text:,.0f}", textposition="outside", cliponaxis=False)
            fig = U.estilo(fig)
        U.mostrar(fig, "Requiere precios de combustible valorizados en el periodo.", key="g_coppax")

    U.titulo("Financiero tripulación", "Minutos liquidados (TIEMPO PILOTOS) vs. mínimo garantizado SMLV y total COP por tripulante.")
    periodo = selector_mes("dash_liq_mes", "Mes de liquidación")
    ini, fin = limites_mes(periodo)
    liq, det = db.datos_liquidacion(ini, fin, periodo)
    if liq.empty:
        st.caption("Sin liquidación para el mes (requiere libros de vuelo con tripulación y TIEMPO PILOTOS).")
    else:
        g1, g2 = st.columns(2)
        with g1:
            fig = go.Figure()
            fig.add_bar(x=liq["NOMBRE"], y=liq["MIN VOLADOS"], marker_color=U.SERIE, name="Minutos")
            smlv = db.get_param("min_smlv")
            if smlv:
                fig.add_hline(y=float(smlv), line_dash="dash", line_color=U.AMBER, annotation_text=f"SMLV {U.num(smlv)} min")
            fig.update_layout(title="Minutos por tripulante vs. mínimo garantizado")
            U.mostrar(U.estilo(fig), key="g_min")
        with g2:
            U.mostrar(U.barras_h(liq.assign(TOTAL=pd.to_numeric(liq["TOTAL A PAGAR (COP)"], errors="coerce").fillna(0)), "NOMBRE", "TOTAL",
                                 "Total COP liquidado por tripulante", "$,.0f"), "Aún no hay valores a pagar en el mes.", key="g_cop")

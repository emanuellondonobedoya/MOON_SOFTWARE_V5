# -*- coding: utf-8 -*-
"""
Moon Aerolínea · Cuentas por pagar (mod_cxp.py)

Para qué sirve: el tablero de cuentas por pagar de Contabilidad (antes en Google Sheets). Se carga el reporte de Siigo,
se ven vencidos, por vencer y antigüedad, se marcan las facturas pagadas o «No pagar» y se descarga el detalle en PDF o Excel.
Los gastos de viaje y anticipos no suman en el total por pagar.
"""
from __future__ import annotations


import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import database as db
import datos_v5 as DV
import exports as X
import rules_engine as R
import rules_v5 as RV
import ui_comun as C
import ui_styles as U
from ui_comun import XLSX, _tabla, flash, guardar_con_clausula


def modulo_cxp(u):
    U.encabezado("cxp")
    with C.permiso("cxp"):
        tab1, tab2 = st.tabs(["📊 Tablero", "📥 Cargar reporte de Siigo"])
        with tab2:
            _cargar(u)
        with tab1:
            _tablero(u)


def _cargar(u):
    if not C.puede_editar():
        C.aviso_solo_lectura()
        return
    c1, c2, c3 = st.columns([1.4, 1, 1])
    empresa = c1.selectbox("Empresa", [e for e, _ in DV.EMPRESAS_CXP], key="cxp_emp")
    moneda = dict(DV.EMPRESAS_CXP)[empresa]
    archivo = c2.file_uploader("Reporte de Siigo (Excel o CSV)", type=["xlsx", "xls", "csv"], key="cxp_up")
    if archivo is None:
        st.caption("Suba el reporte de cuentas por pagar tal como lo descarga de Siigo. Las columnas se reconocen solas.")
        return
    try:
        datos, enc = DV.leer_cxp(archivo.name, archivo.getvalue())
    except Exception as exc:
        st.error(f"No se pudo leer el archivo: {exc}")
        return
    auto = RV.detectar_columnas_cxp(enc)
    st.caption("Revise qué columna corresponde a cada dato.")
    mapa = {}
    cols = st.columns(len(RV.CAMPOS_CXP))
    for c, (campo, etiqueta) in zip(cols, RV.CAMPOS_CXP.items()):
        opciones = ["—"] + enc
        mapa[campo] = c.selectbox(etiqueta, opciones, index=opciones.index(auto[campo]) if campo in auto else 0, key=f"cxp_map_{campo}")
    mapa = {k: v for k, v in mapa.items() if v != "—"}
    st.dataframe(datos.head(8), hide_index=True, width="stretch")
    faltan = [k for k in ("proveedor", "saldo") if k not in mapa]
    pulsado, motivo = guardar_con_clausula(u, "cxp_imp", f"Cargar {len(datos)} filas en {empresa}", extra_ok=not faltan)
    if faltan:
        st.warning("Falta indicar la columna de: " + ", ".join(RV.CAMPOS_CXP[f] for f in faltan))
    if pulsado:
        ok, msg = DV.importar_cxp(datos, mapa, empresa, moneda, archivo.name, u, motivo)
        flash(msg if ok else "", [] if ok else [msg])
        st.rerun()


def _tablero(u):
    docs = db.df_sql("SELECT * FROM cxp_documentos WHERE activo=1 ORDER BY proveedor, vencimiento")
    if docs.empty:
        U.vacio("🧾", "Sin cuentas por pagar cargadas", "Suba el reporte de Siigo en la pestaña «Cargar reporte».")
        return
    empresa = st.segmented_control("Empresa", [e for e, _ in DV.EMPRESAS_CXP], default=DV.EMPRESAS_CXP[0][0], key="cxp_tab_emp",
                                   required=True)
    d = docs[docs["empresa"] == empresa]
    if d.empty:
        st.caption("Sin datos para esta empresa.")
        return
    moneda = d["moneda"].iloc[0]
    fmt = (lambda v: f"USD {v:,.2f}") if moneda == "USD" else U.cop
    rows = [{**r, "vencimiento": r.get("vencimiento")} for r in d.to_dict("records")]
    r = RV.resumen_cxp(rows, db.hoy())
    U.kpi_fila([{"label": "Total por pagar", "value": fmt(r["total"])}, {"label": "Vencido", "value": fmt(r["vencido"]), "tono": "mal"},
                {"label": "Por vencer", "value": fmt(r["por_vencer"])}, {"label": "Por vencer en 7 días", "value": fmt(r["por_vencer_7"])},
                {"label": "Gastos de viaje", "value": fmt(r["viajes"])}, {"label": "Anticipos y saldos a favor", "value": fmt(r["anticipos"])}])
    g1, g2 = st.columns(2)
    with g1:
        ant = pd.DataFrame({"TRAMO": list(r["antiguedad"]), "VALOR": list(r["antiguedad"].values())})
        fig = go.Figure(go.Bar(x=ant["TRAMO"], y=ant["VALOR"], marker_color=[U.SKY, U.AMBER, "#E07B39", U.ESTADO_GRAF["ROJO"]],
                               text=[U.cop(v) for v in ant["VALOR"]], textposition="outside", cliponaxis=False))
        fig.update_layout(title="Antigüedad de lo vencido")
        U.mostrar(U.estilo(fig, 320), key="cxp_ant")
    with g2:
        sem = pd.DataFrame([{"SEMANA": f"Sem. {k:%d/%m}", "VALOR": v} for k, v in sorted(r["semanas"].items())])
        if not sem.empty:
            fig = go.Figure(go.Bar(x=sem["SEMANA"], y=sem["VALOR"], marker_color=U.SKY, text=[U.cop(v) for v in sem["VALOR"]],
                                   textposition="outside", cliponaxis=False))
            fig.update_layout(title="Vencimientos por semana")
            U.mostrar(U.estilo(fig, 320), key="cxp_sem")
        else:
            U.mostrar(None, "Sin vencimientos futuros.")
    with st.expander("🏢 Mayores proveedores"):
        mp = d[d["estado"] != "PAGADA"].groupby("proveedor", as_index=False)["saldo"].sum().nlargest(5, "saldo")
        _tabla(mp, hide_index=True, width="stretch")

    U.titulo("Detalle por factura", "Marque las que va a pagar, luego cambie el estado o descargue el archivo.")
    buscar = st.text_input("Buscar proveedor, NIT o factura", key="cxp_bus")
    tipo = st.segmented_control("Tipo", ["Todas", "Solo por pagar", "Solo vencidas", "Gastos de viaje y anticipos"], default="Solo por pagar",
                                key="cxp_tipo", required=True)
    v = d.copy()
    v["GRUPO"] = [RV.grupo_cxp(x) for x in v.to_dict("records")]
    v["DÍAS DE MORA"] = [max(0, (db.hoy() - R.parse_fecha(x)).days) if R.parse_fecha(x) and R.parse_fecha(x) < db.hoy() else 0
                         for x in v["vencimiento"]]
    if tipo == "Solo por pagar":
        v = v[(v["estado"] != "PAGADA") & (v["GRUPO"] == "FACTURA") & (v["estado"] != "NO PAGAR")]
    elif tipo == "Solo vencidas":
        v = v[(v["estado"] != "PAGADA") & (v["DÍAS DE MORA"] > 0)]
    elif tipo == "Gastos de viaje y anticipos":
        v = v[v["GRUPO"] != "FACTURA"]
    if buscar:
        b = buscar.lower()
        v = v[v[["proveedor", "nit", "documento"]].fillna("").astype(str).apply(lambda s: s.str.lower().str.contains(b, regex=False)).any(axis=1)]
    vista = pd.DataFrame({"ID": v["id"], "PROVEEDOR": v["proveedor"], "NIT": v["nit"], "TIPO": v["codigo"], "GRUPO": v["GRUPO"],
                          "DOCUMENTO": v["documento"], "VENCE": v["vencimiento"], "DÍAS DE MORA": v["DÍAS DE MORA"],
                          "SALDO": v["saldo"], "ESTADO": v["estado"]})
    vista.insert(0, "PAGAR", False)
    ed = st.data_editor(vista, hide_index=True, width="stretch", disabled=[c for c in vista.columns if c != "PAGAR"],
                        column_config={"SALDO": st.column_config.NumberColumn(format="$ %d" if moneda == "COP" else "%.2f"),
                                       "VENCE": st.column_config.DateColumn(format="DD/MM/YYYY")}, key=f"cxp_ed_{empresa}_{tipo}")
    sel = ed[ed["PAGAR"]]
    total_sel = float(sel["SALDO"].sum()) if not sel.empty else 0.0
    st.metric("Total seleccionado", fmt(total_sel))
    c1, c2, c3, c4 = st.columns(4)
    metodo = c1.selectbox("Método de pago", ["Transferencia Bancolombia", "Transferencia Davivienda", "Transferencia Colpatria", "Otro"], key="cxp_met")
    if c2.button("✅ Marcar pagadas", type="primary", disabled=sel.empty, key="cxp_pag", width="stretch"):
        ok, msg = DV.marcar_cxp([int(i) for i in sel["ID"]], "PAGADA", u, metodo)
        flash(msg, [] if ok else [msg])
        st.rerun()
    if c3.button("🚫 No pagar", disabled=sel.empty, key="cxp_no", width="stretch", help="Para gastos de viaje con anticipo sin legalizar"):
        DV.marcar_cxp([int(i) for i in sel["ID"]], "NO PAGAR", u)
        st.rerun()
    if c4.button("↩️ Volver a pendiente", disabled=sel.empty, key="cxp_pen", width="stretch"):
        DV.marcar_cxp([int(i) for i in sel["ID"]], "PENDIENTE", u)
        st.rerun()
    d1, d2 = st.columns(2)
    d1.download_button("⬇️ Descargar Excel", X.tabla(vista.drop(columns=["PAGAR"]), "Cuentas por pagar"),
                       f"Moon_CxP_{empresa.replace(' ', '_')}.xlsx", XLSX, key="cxp_xl", width="stretch")
    d2.download_button("⬇️ Descargar PDF", X.pdf_tabla(f"Cuentas por pagar · {empresa}", f"Corte {db.hoy():%d/%m/%Y}",
                                                     [("Total por pagar", fmt(r["total"])), ("Vencido", fmt(r["vencido"]))],
                                                     vista.drop(columns=["PAGAR", "ID"]), derecha={"SALDO"}),
                       f"Moon_CxP_{empresa.replace(' ', '_')}.pdf", "application/pdf", key="cxp_pdf", width="stretch")
    if not sel.empty:
        with st.expander("🏦 Archivo para el banco (pagos seleccionados)"):
            plantillas = db.get_param("bancos_plantillas", {}) or {}
            banco = st.selectbox("Banco", list(plantillas) or ["Bancolombia"], key="cxp_banco")
            filas = [{"nit": r.NIT, "proveedor": r.PROVEEDOR, "valor": r.SALDO, "referencia": r.DOCUMENTO} for r in sel.itertuples()]
            st.caption("Las columnas y el separador se ajustan en Configuración → Sistema (formato oficial del banco).")
            st.download_button("⬇️ Descargar plano bancario", X.plano_banco(filas, plantillas.get(banco, {})),
                               f"Moon_Pagos_{banco}_{db.hoy():%Y%m%d}.txt", "text/plain", key="cxp_banco_dl")

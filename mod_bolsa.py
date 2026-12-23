# -*- coding: utf-8 -*-
"""
Moon Aerolínea · Bolsa de combustible (mod_bolsa.py)

Para qué sirve: cuánto dinero queda para pagar a cada proveedor de combustible. Las recargas se registran aquí; cada recibo
guardado se descuenta solo. Verde = hay saldo · amarillo = bajo el límite · rojo = se le debe al proveedor.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

import database as db
import datos_v5 as DV
import exports as X
import ui_comun as C
import ui_styles as U
from ui_comun import XLSX, _tabla

COLOR_ESTADO = {"VERDE": "🟢", "AMARILLO": "🟡", "ROJO": "🔴", "SIN BOLSA": "⚪"}


def modulo_bolsa(u):
    U.encabezado("bolsa")
    with C.permiso("bolsa"):
        tab1, tab2, tab3 = st.tabs(["📊 Saldos y movimientos", "➕ Recargas y ajustes", "🏢 Proveedores y límites"])
        with tab1:
            _saldos(u)
        with tab2:
            _recargas(u)
        with tab3:
            C.editor_gestion(db.df_gestion("proveedores_combustible"), tabla="proveedores_combustible", key="bol_prov", usuario=u,
                             modulo="CONTABILIDAD", columnas=[("PROVEEDOR", "nombre", "texto"), ("NIT", "nit", "texto"),
                                                              ("LÍMITE DE ALERTA (COP)", "limite_pesos", "real", None, "Aviso amarillo cuando el saldo baje de este valor"),
                                                              ("LÍMITE (DÍAS DE COBERTURA)", "limite_dias", "real", None, "Aviso amarillo cuando alcance para menos días"),
                                                              ("BOLSA DESDE", "bolsa_desde", "fecha", None, "Desde esta fecha se descuentan los recibos"),
                                                              ("NOTAS", "notas", "texto")])


def _saldos(u):
    bolsas = DV.bolsas()
    if not bolsas:
        U.vacio("⛽", "Sin proveedores", "Agregue el proveedor en la pestaña «Proveedores y límites».")
        return
    cols = st.columns(len(bolsas))
    for c, b in zip(cols, bolsas):
        with c:
            tono = {"ROJO": "mal", "AMARILLO": "alerta", "VERDE": "bien"}.get(b["estado"], "")
            U.kpi(f"{COLOR_ESTADO.get(b['estado'], '')} {b['proveedor']}", U.cop(b["saldo"]),
                  nota=(f"Alcanza para {b['dias']:.0f} día(s)" if b["dias"] is not None and b["saldo"] > 0 else
                        "Se le debe al proveedor" if b["estado"] == "ROJO" else "Sin recargas registradas"), tono=tono)
    p = st.selectbox("Ver movimientos de", [b["proveedor"] for b in bolsas], key="bol_ver")
    b = next(x for x in bolsas if x["proveedor"] == p)
    mov = pd.DataFrame([{"FECHA": m["fecha"], "TIPO": m["tipo"], "RECIBO": m.get("recibo"), "RUTA": m.get("ruta"),
                         "MATRÍCULA": m.get("matricula"), "GALONES": m.get("galones"), "VALOR": m["valor"], "SALDO": m["saldo"],
                         "NOTA": m.get("detalle")} for m in b["movimientos"]])
    if not mov.empty:
        mov = mov.sort_values(["FECHA"], ascending=False)
    c1, c2 = st.columns(2)
    c1.metric("Consumo de hoy", U.cop(b["hoy"]))
    c2.metric("Consumo del mes", U.cop(b["mes"]))
    if b["sin_valor"]:
        st.info(f"{b['sin_valor']} recibo(s) sin precio: no descuentan hasta que se valoricen.")
    _tabla(mov, hide_index=True, width="stretch", column_config={"VALOR": st.column_config.NumberColumn(format="$ %d"),
                                                                 "SALDO": st.column_config.NumberColumn(format="$ %d"),
                                                                 "GALONES": st.column_config.NumberColumn(format="%.1f")})
    st.download_button("⬇️ Descargar movimientos (Excel)", X.tabla(mov, f"Bolsa {p}"), f"Moon_Bolsa_{p.replace(' ', '_')}.xlsx", XLSX,
                       key="bol_dl")


def _recargas(u):
    U.titulo("Registrar una recarga o un ajuste", "La recarga suma saldo. El ajuste corrige la bolsa y necesita una nota de al menos 5 letras.")
    provs = db.consulta("SELECT nombre FROM proveedores_combustible WHERE activo=1 ORDER BY nombre")
    if not provs:
        st.info("Primero cree el proveedor en «Proveedores y límites».")
        return
    C.editor_gestion(db.df_gestion("bolsa_combustible_movimientos"), tabla="bolsa_combustible_movimientos", key="bol_mov", usuario=u,
                     modulo="CONTABILIDAD", columnas=[("PROVEEDOR", "proveedor", "select", [p["nombre"] for p in provs]),
                                                      ("FECHA", "fecha", "fecha"), ("TIPO", "tipo", "select", ["RECARGA", "AJUSTE"]),
                                                      ("VALOR (COP)", "valor", "real", None, "Recarga: positivo. Ajuste: negativo si resta."),
                                                      ("NOTA", "nota", "texto", None, "Obligatoria en los ajustes"),
                                                      ("SOPORTE", "soporte", "texto", None, "Número de comprobante o consignación")])

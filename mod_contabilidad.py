# -*- coding: utf-8 -*-
"""
X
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




def modulo_contabilidad(u):
    C.requiere("contabilidad")
    U.page_title("Contabilidad", "Combustible, facturación del proveedor, liquidación de tripulación y plano contable", "💼")
    U.hero("Combustible, horas y honorarios con trazabilidad total.",
           "Concilia tiquetes contra libros de vuelo y contra la factura del proveedor, liquida TIEMPO PILOTOS y exporta a Siigo.",
           "Conciliación a 3 vías")
    secciones = ["⛽ Conciliación", "🧾 Facturas proveedor", "⏱️ Liquidación", "💲 Tarifas y fórmulas", "📒 Siigo",
                 "🗂️ Soportes", "🔍 Auditoría IA", "📦 Consolidados", "📤 Respaldo"]
    sec = st.segmented_control("Sección", secciones, default=secciones[0], key="cont_sec", required=True, label_visibility="collapsed")
    with C.permiso("contabilidad"):
        if sec.startswith("⛽"):
            tab_conciliacion(u)
        elif sec.startswith("🧾"):
            G.render_facturas(u)
        elif sec.startswith("⏱️"):
            tab_liquidacion(u)
        elif sec.startswith("💲"):
            G.render_tarifas(u, "CONTABILIDAD", editor_tiempo_pilotos)
        elif sec.startswith("📒"):
            G.render_siigo(u)
        elif sec.startswith("🗂️"):
            tab_soportes_contables(u)
        elif sec.startswith("🔍"):
            MCI.render_auditoria_area("CONTABILIDAD", u, "audc")
        elif sec.startswith("📦"):
            MCI.render_consolidados("CONTABILIDAD", u, "conc")
        else:
            U.titulo("📤 Carga de Respaldo (Tiquete / Libro de Vuelo)", "Para soportes que el piloto no cargó. Queda trazado que lo cargó Contabilidad.")
            if C.puede_editar():
                MC.render_captura_documental(u, ["COMB", "LV"], "CONTABILIDAD", "contres")
            else:
                C.aviso_solo_lectura()


MAPA_TIQUETES = {"RECIBO": "recibo", "BOLETO": "numero_boleto", "FECHA": "fecha_consumo", "HORA": "hora_min", "ESTACION": "estacion",
                 "MATRICULA": "matricula", "PRODUCTO": "producto", "GALONES": "galones", "VALOR UNIT": "valor_unit",
                 "VALOR TOTAL": "valor_total", "PILOTO": "piloto_nombre", "OBSERVACION": "observacion"}


def _vista_conciliacion(desde, hasta):
    tiq = db.df_tiquetes(desde, hasta)
    tramos = db.df_tramos(desde, hasta)
    p = db.params_dict()
    conc, sin_tiq = R.conciliar_combustible(db._lista(tiq), db._lista(tramos), p.get("tolerancia_galones_pct") or 2,
                                            p.get("tolerancia_galones_abs") or 2)
    cmap = {c["tiquete_id"]: c for c in conc}
    v = db.vista_tiquetes(tiq)
    if not v.empty:
        v.insert(9, "GAL LIBRO", v["ID"].map(lambda i: cmap.get(i, {}).get("gal_libro")).astype(float))
        v.insert(10, "DIF. GAL", v["ID"].map(lambda i: cmap.get(i, {}).get("dif_gal")).astype(float))
        v.insert(11, "CONCILIACIÓN", v["ID"].map(lambda i: cmap.get(i, {}).get("estado")))
        v.insert(12, "LIBRO Nº", v["ID"].map(lambda i: cmap.get(i, {}).get("numero_libro")))
    return tiq, tramos, v, cmap, sin_tiq


def tab_conciliacion(u):
    desde, hasta = rango_fechas("conc_rg")
    tiq, tramos, v, cmap, sin_tiq = _vista_conciliacion(desde, hasta)
    if v.empty:
        U.vacio("⛽", "Sin tiquetes en el periodo", "Cuando los pilotos carguen tiquetes aparecerán aquí para conciliar y valorizar.")
        return
    gal = v["GALONES"].sum()
    valor = v["VALOR TOTAL"].sum(min_count=1)
    sin_precio = int(v["VALOR UNIT"].isna().sum())
    concil = int((v["CONCILIACIÓN"] == "CONCILIADO").sum())
    U.kpi_fila([{"label": "Tiquetes", "value": f"{len(v):,}"}, {"label": "Galones", "value": U.num(gal, 1)},
                {"label": "Valorizado", "value": U.cop(valor)},
                {"label": "Sin precio", "value": f"{sin_precio}", "tono": "alerta" if sin_precio else "bien",
                 "nota": "Dato manual pendiente" if sin_precio else "Todo valorizado"},
                {"label": "Conciliados con libro", "value": f"{concil}/{len(v)}", "tono": "bien" if concil == len(v) else "alerta"}])
    g1, g2 = st.columns(2)
    with g1:
        U.mostrar(U.barras_h(v, "MATRICULA", "GALONES", "Galones por aeronave"))
    with g2:
        U.mostrar(U.dona(v.assign(N=1), "CONCILIACIÓN", "N", "Estado de conciliación", f"{len(v)}<br>tiquetes"))

    with st.container(border=True):
        U.titulo("💲 Valorizar tiquetes sin precio", "Se aplica la tarifa vigente de la estación y fecha de cada tiquete "
                                                       "(o la general si la estación no tiene). Sin tarifa = queda pendiente.")
        pendientes = v[v["VALOR UNIT"].isna()]
        tarifas = db._lista(db.df_gestion("tarifas_combustible"))
        if pendientes.empty:
            st.caption("No hay tiquetes pendientes de valorizar en el periodo.")
        else:
            prev = pd.DataFrame([{"RECIBO": r["RECIBO"], "FECHA": r["FECHA"], "ESTACIÓN": r["ESTACION"], "PRODUCTO": r["PRODUCTO"],
                                  "GALONES": r["GALONES"],
                                  "TARIFA VIGENTE": R.precio_combustible_vigente(tarifas, r["PRODUCTO"], r["ESTACION"], r["FECHA"])[0]}
                                 for _, r in pendientes.iterrows()])
            n_con = int(prev["TARIFA VIGENTE"].notna().sum())
            _tabla(prev, hide_index=True, width="stretch", column_config={
                "TARIFA VIGENTE": st.column_config.NumberColumn("TARIFA VIGENTE (COP/gal)", format="$ %d"),
                "GALONES": st.column_config.NumberColumn(format="%.1f")})
            if n_con < len(prev):
                U.aviso_manual(f"{len(prev) - n_con} tiquete(s) sin tarifa para su estación/fecha: registre la tarifa en "
                               "'💲 Tarifas y fórmulas', cargue la factura del proveedor o digite el precio en la tabla.")
            pulsado, motivo = guardar_con_clausula(u, "conc_aplicar", f"Aplicar tarifas vigentes a {n_con} tiquete(s)",
                                                   extra_ok=n_con > 0)
            if pulsado:
                n, errores, _ = db.valorizar_tiquetes_pendientes(desde, hasta, u, motivo)
                flash(f"{n} tiquete(s) valorizados con la tarifa vigente.", errores)
                st.rerun()

    U.titulo("Tabla de conciliación (editable y auditada)", "Precio en blanco = pendiente. VALOR TOTAL se recalcula con la fórmula "
                                                                     "vigente del valor del combustible (o se digita).")
    vista = a_objeto(v.copy(), ["HORA", "ESTACION", "MATRICULA", "RECIBO", "BOLETO", "PRODUCTO", "PILOTO", "OBSERVACION", "CONCILIACIÓN", "LIBRO Nº"])
    cfg = {"GALONES": st.column_config.NumberColumn(format="%.1f"), "GAL LIBRO": st.column_config.NumberColumn(format="%.1f"),
           "DIF. GAL": st.column_config.NumberColumn(format="%+.1f"), "VALOR UNIT": st.column_config.NumberColumn("✍️ VALOR UNIT", format="$ %d"),
           "VALOR TOTAL": st.column_config.NumberColumn(format="$ %d"),
           "PRODUCTO": st.column_config.SelectboxColumn(options=R.PRODUCTOS)}
    editor_auditado(vista, key="conc_ed", tabla="combustible_tiquetes", modulo="CONTABILIDAD", usuario=u, column_config=cfg,
                    mapa=MAPA_TIQUETES)
    if sin_tiq:
        st.warning(f"{len(sin_tiq)} tramo(s) del libro de vuelo registran tanqueo sin tiquete cargado (documento faltante). "
                   "Puede corregir aquí el dato del libro si fue un error de lectura.")
        st_df = pd.DataFrame([{"ID": t["id"], "FECHA": t["fecha"], "MATRÍCULA": t["matricula"], "LIBRO Nº": t.get("numero_libro"),
                               "VUELO": t.get("numero_vuelo"), "GAL TANQ.": R.a_float(t.get("galones_tanqueados")),
                               "RECIBO EN LIBRO": t.get("recibo_combustible"), "PILOTO": t.get("piloto_nombre")} for t in sin_tiq])
        st_df = a_objeto(st_df, ["FECHA", "MATRÍCULA", "LIBRO Nº", "VUELO", "RECIBO EN LIBRO", "PILOTO"])
        editor_auditado(st_df, key=f"conc_sintiq_{desde}_{hasta}", tabla="tramos_vuelo", modulo="CONTABILIDAD", usuario=u,
                        mapa={"VUELO": "numero_vuelo", "GAL TANQ.": "galones_tanqueados", "RECIBO EN LIBRO": "recibo_combustible"},
                        column_config={"GAL TANQ.": st.column_config.NumberColumn(format="%.1f")})
    with st.expander("🔎 Confrontar tiquete y libro de vuelo lado a lado"):
        ids = v["ID"].tolist()
        etiquetas = {int(r.ID): f"#{r.ID} · {r.FECHA} · {r.MATRICULA} · {r.RECIBO} · {r.GALONES:,.1f} gal" for r in v.itertuples()}
        sel = st.selectbox("Tiquete", ids, format_func=lambda i: etiquetas.get(i, str(i)), key="conc_vis")
        fila = tiq[tiq["id"] == sel].iloc[0]
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Tiquete de combustible**")
            visor(fila["ruta_archivo"])
        with c2:
            st.markdown("**Libro de vuelo conciliado**")
            c = cmap.get(sel, {})
            lib = tramos[tramos["libro_id"] == c.get("libro_id")] if c.get("libro_id") else pd.DataFrame()
            visor(lib.iloc[0]["ruta_archivo"] if not lib.empty else None)
    bloque_eliminar("combustible_tiquetes", v["ID"].tolist(),
                    {int(r.ID): f"#{r.ID} · {r.FECHA} · {r.MATRICULA} · {r.RECIBO}" for r in v.itertuples()}, u, "CONTABILIDAD", "conc_del")


def editor_tiempo_pilotos(u, key, modulo):
    with C.permiso("formulas"):
        _editor_tiempo_pilotos(u, key, modulo)


def _editor_tiempo_pilotos(u, key, modulo):
    p = db.params_dict()
    cfg = db.cfg_tiempo_pilotos(p)
    with st.expander(f"⚙️ Regla TIEMPO PILOTOS · modo actual: **{cfg['modo']}**"):
        if not C.puede_editar():
            st.caption(f"Fórmula: {cfg.get('formula') or '—'} · rangos: {len(cfg.get('rangos') or [])} · base: {cfg.get('base')}")
        st.caption("MANUAL = la columna queda en blanco para digitar fila por fila. FORMULA = expresión en minutos. "
                   "RANGOS = tabla por rangos de minutos. Un valor digitado a mano siempre prevalece.")
        modos = ["MANUAL", "FORMULA", "RANGOS"]
        modo = st.radio("Modo", modos, index=modos.index(cfg["modo"]) if cfg["modo"] in modos else 0, horizontal=True, key=f"{key}_modo")
        formula = st.text_input("Fórmula (resultado en minutos)", cfg.get("formula") or "", key=f"{key}_formula",
                                help=f"Variables: {', '.join(R.VARS_TIEMPO_PILOTOS)}. Funciones: si(cond, a, b), min, max, redondear, techo, piso.")
        err = R.validar_formula(formula, R.VARS_TIEMPO_PILOTOS) if R.texto(formula) else None
        if err:
            st.error(err)
        elif R.texto(formula):
            ej, _ = R.evaluar_formula(formula, R.variables_tramo({"tiempo_vuelo_min": 26, "tiempo_total_min": 34}, 0))
            st.caption(f"Ejemplo con vuelo 0:26 y bloque 0:34 → {R.fmt_duracion(ej) if ej is not None else 'sin resultado'}")
        base = st.selectbox("Comparar rangos contra", ["tiempo_vuelo", "tiempo_total"],
                            index=0 if cfg["base"] != "tiempo_total" else 1, key=f"{key}_base")
        rangos = pd.DataFrame(cfg.get("rangos") or [], columns=["desde", "hasta", "resultado"])
        rangos = a_numero(rangos, ["desde", "hasta"])
        rangos["resultado"] = rangos["resultado"].astype(object)
        ed = _editor(rangos, num_rows="dynamic", key=f"{key}_rangos", hide_index=True, width="stretch",
                            column_config={"desde": st.column_config.NumberColumn("Desde (min)"),
                                           "hasta": st.column_config.NumberColumn("Hasta (min)"),
                                           "resultado": st.column_config.TextColumn("Resultado (min o fórmula)")})
        lista, errores = [], []
        for _, r in ed.iterrows():
            if R.es_vacio(r["resultado"]) and R.es_vacio(r["desde"]) and R.es_vacio(r["hasta"]):
                continue
            e2 = R.validar_formula(str(r["resultado"]), R.VARS_TIEMPO_PILOTOS) if not R.es_vacio(r["resultado"]) else "Resultado vacío"
            if e2:
                errores.append(f"Rango {r['desde']}-{r['hasta']}: {e2}")
            lista.append({"desde": R.a_float(r["desde"]), "hasta": R.a_float(r["hasta"]), "resultado": R.texto(r["resultado"])})
        for e2 in errores:
            st.error(e2)
        ajuste = st.number_input("ajuste_min (variable disponible en fórmulas)", value=float(cfg.get("ajuste_min") or 0), step=1.0, key=f"{key}_aj")
        pulsado, motivo = guardar_con_clausula(u, f"{key}_save", "Guardar regla TIEMPO PILOTOS", extra_ok=not err and not errores)
        if pulsado:
            for clave, valor in (("tp_modo", modo), ("tp_formula", formula), ("tp_rangos", json.dumps(lista)),
                                 ("tp_rangos_base", base), ("tp_ajuste_min", ajuste)):
                db.set_param(clave, valor, u, motivo, modulo)
            flash("Regla TIEMPO PILOTOS actualizada.")
            st.rerun()


def tab_liquidacion(u):
    c1, c2 = st.columns([1, 3])
    with c1:
        periodo = selector_mes("liq_mes", "Periodo de liquidación")
    ini, fin = limites_mes(periodo)
    if db.periodo_mensual_cerrado("CONTABILIDAD", periodo):
        st.info(f"El periodo {periodo} está congelado: los cambios requieren que Gerencia lo reabra.")
    editor_tiempo_pilotos(u, "liq_tp", "CONTABILIDAD")
    liq, det = db.datos_liquidacion(ini, fin, periodo)
    if det.empty:
        U.vacio("⏱️", "Sin tramos de libro de vuelo en el periodo", "La liquidación se alimenta de los libros de vuelo confirmados.")
        return
    pend = int(det["_tp"].isna().sum())
    total = pd.to_numeric(liq["TOTAL A PAGAR (COP)"], errors="coerce").sum(min_count=1) if not liq.empty else None
    U.kpi_fila([{"label": "Tramos del periodo", "value": f"{len(det):,}"},
                {"label": "Tramos sin TIEMPO PILOTOS", "value": f"{pend}", "tono": "alerta" if pend else "bien",
                 "nota": "Dato manual / fórmula pendiente" if pend else "Completo"},
                {"label": "Tripulantes", "value": f"{len(liq)}"},
                {"label": "Total a pagar", "value": U.cop(total)}])

    U.titulo("Detalle de tramos · TIEMPO PILOTOS", "Edite la columna en H:MM. Vacíe una celda manual para volver a la regla configurada.")
    vista = det.drop(columns=[c for c in det.columns if c.startswith("_")] + ["LIBRO_ID"]).rename(columns={"TRAMO_ID": "ID"})
    vista = a_objeto(vista, list(vista.columns.drop("ID")))
    editor_auditado(vista, key=f"liq_det_{periodo}", tabla="tramos_vuelo", modulo="CONTABILIDAD", usuario=u,
                    mapa={"TIEMPO PILOTOS": "tiempo_pilotos_min"},
                    column_config={"TIEMPO PILOTOS": st.column_config.TextColumn("✍️ TIEMPO PILOTOS", help="H:MM")})

    U.titulo("Liquidación por tercero (cédula)", "PTL = piloto al mando · PCA = copiloto. Las celdas ✍️ admiten ajuste manual con motivo.")
    if liq.empty:
        st.caption("No hay tripulación identificada en los tramos.")
        return
    version = ss.get("liq_tab_v", 0)
    k = f"liq_tab_{periodo}_{version}"
    vliq = liq.drop(columns=["CLAVE"]).copy()
    vliq = a_numero(vliq, ["MIN SMLV", "VALOR HORA", "VALOR MINUTO", "TOTAL A PAGAR (COP)"])
    bloqueadas = list(vliq.columns) if not C.puede_editar() else [c for c in vliq.columns if c not in R.LIQ_EDITABLES]
    _editor(vliq, key=k, hide_index=True, width="stretch", disabled=bloqueadas,
                   column_config={"CATEGORIA": st.column_config.SelectboxColumn("✍️ CATEGORIA", options=["PTL", "PCA"]),
                                  "MIN PILOTO": st.column_config.NumberColumn("✍️ MIN PILOTO"),
                                  "MIN COPILOTO": st.column_config.NumberColumn("✍️ MIN COPILOTO"),
                                  "MIN SMLV": st.column_config.NumberColumn("✍️ MIN SMLV"),
                                  "VALOR HORA": st.column_config.NumberColumn("✍️ VALOR HORA", format="$ %d"),
                                  "VALOR MINUTO": st.column_config.NumberColumn(format="$ %.2f"),
                                  "TOTAL A PAGAR (COP)": st.column_config.NumberColumn("✍️ TOTAL A PAGAR (COP)", format="$ %d")})
    cambios = (ss.get(k) or {}).get("edited_rows") or {}
    if cambios:
        with st.container(border=True):
            pulsado, motivo = guardar_con_clausula(u, f"{k}_g", "💾 Guardar ajustes de liquidación")
            if pulsado:
                errores = []
                for idx, cols in cambios.items():
                    clave = liq.iloc[int(idx)]["CLAVE"]
                    for col, val in cols.items():
                        ok, msg = db.guardar_ajuste_liquidacion(periodo, clave, R.LIQ_EDITABLES[col], val, u, motivo)
                        if not ok:
                            errores.append(msg)
                ss["liq_tab_v"] = version + 1
                flash("Ajustes registrados en la bitácora.", errores)
                st.rerun()
    smlv = db.get_param("min_smlv")
    fig = go.Figure()
    fig.add_bar(x=liq["NOMBRE"], y=liq["MIN PILOTO"], name="Min. piloto (PTL)", marker_color=U.NAVY)
    fig.add_bar(x=liq["NOMBRE"], y=liq["MIN COPILOTO"], name="Min. copiloto (PCA)", marker_color=U.SKY)
    if smlv:
        fig.add_hline(y=float(smlv), line_dash="dash", line_color=U.AMBER, annotation_text=f"Mínimo SMLV {U.num(smlv)} min")
    fig.update_layout(barmode="stack", title="Minutos por tripulante vs. mínimo garantizado")
    U.mostrar(U.estilo(fig, 380))
    aud = db.df_auditoria(ini, fin)
    aud = aud[aud["tabla_afectada"].isin(["tramos_vuelo", "liquidacion_ajustes", "combustible_tiquetes", "libros_vuelo"]) &
              aud["accion"].isin(["EDITAR", "CORRECCION_IA", "ELIMINAR"])] if not aud.empty else aud
    st.download_button("⬇️ Descargar Excel de liquidación", X.excel_liquidacion(liq, det, db.vista_tiquetes(db.df_tiquetes(ini, fin)), aud, periodo, u),
                       f"Moon_Liquidacion_Pilotos_{periodo.replace('-', '_')}.xlsx", XLSX, key="liq_dl", type="primary")


def tab_soportes_contables(u):
    desde, hasta = rango_fechas("sop_rg")
    tipo = st.segmented_control("Ver", ["📘 Libros de vuelo", "⛽ Tiquetes"], default="📘 Libros de vuelo", key="sop_tipo", required=True)
    if tipo.startswith("📘"):
        libros = db.df_libros(desde, hasta)
        if libros.empty:
            U.vacio("📘", "Sin libros de vuelo en el periodo", "Use la carga de respaldo si el piloto no los envió.")
            return
        etiquetas = {int(r.id): f"{r.fecha} · {r.matricula} · Libro Nº {r.numero_libro or 's/n'} · {r.piloto_nombre or ''}"
                     for r in libros.itertuples()}
        sel = st.selectbox("Libro de vuelo", list(etiquetas), format_func=etiquetas.get, key="sop_libro")
        fila = libros[libros["id"] == sel].iloc[0]
        c1, c2 = st.columns([1, 1.4], gap="large")
        with c1:
            visor(fila["ruta_archivo"])
        with c2:
            U.chips([("Descuadre de totales", "bad")] if fila["descuadre_totales"] else [("Totales cuadrados", "ok")])
            cab = pd.DataFrame([{"ID": int(fila["id"]), "LIBRO Nº": fila["numero_libro"], "FECHA": fila["fecha"], "MATRICULA": fila["matricula"],
                                 "PILOTO": fila["piloto_nombre"], "LICENCIA PILOTO": fila["piloto_licencia"], "CÉDULA PILOTO": fila["piloto_cedula"],
                                 "COPILOTO": fila["copiloto_nombre"], "LICENCIA COPILOTO": fila["copiloto_licencia"],
                                 "CÉDULA COPILOTO": fila["copiloto_cedula"], "OBSERVACIONES": fila["observaciones"]}])
            cab = a_objeto(cab, list(cab.columns.drop("ID")))
            editor_auditado(cab, key=f"sop_cab_{sel}", tabla="libros_vuelo", modulo="CONTABILIDAD", usuario=u,
                            mapa={"LIBRO Nº": "numero_libro", "FECHA": "fecha", "MATRICULA": "matricula", "PILOTO": "piloto_nombre",
                                  "LICENCIA PILOTO": "piloto_licencia", "CÉDULA PILOTO": "piloto_cedula", "COPILOTO": "copiloto_nombre",
                                  "LICENCIA COPILOTO": "copiloto_licencia", "CÉDULA COPILOTO": "copiloto_cedula", "OBSERVACIONES": "observaciones"})
        tr = db.df_tramos(fila["fecha"], fila["fecha"])
        tr = tr[tr["libro_id"] == sel]
        vt = db.vista_tramos(tr).drop(columns=["FECHA", "MATRICULA", "LIBRO Nº", "PILOTO", "COPILOTO", "SOPORTE"])
        vt = a_objeto(vt, [c for c in vt.columns if c not in ("ID", "GAL TANQ.", "LBS SALIDA", "PAX TOTAL", "PAX TRÁNSITO", "LBS LLEGADA", "LBS USADO")])
        vt = a_numero(vt, ["GAL TANQ.", "LBS SALIDA", "PAX TOTAL", "PAX TRÁNSITO", "LBS LLEGADA", "LBS USADO"])
        U.titulo("Tramos del libro (editables con motivo)")
        editor_auditado(vt, key=f"sop_tr_{sel}", tabla="tramos_vuelo", modulo="CONTABILIDAD", usuario=u,
                        mapa={"VUELO": "numero_vuelo", "ORIGEN": "origen", "DESTINO": "destino", "GAL TANQ.": "galones_tanqueados",
                              "RECIBO COMB.": "recibo_combustible", "LBS SALIDA": "lbs_comb_salida", "PAX TOTAL": "pax_total",
                              "PAX TRÁNSITO": "pax_transito", "H. SALIDA": "hora_salida_min", "H. DESPEGUE": "hora_despegue_min",
                              "H. ATERRIZAJE": "hora_aterrizaje_min", "H. LLEGADA": "hora_llegada_min", "T. VUELO": "tiempo_vuelo_min",
                              "T. NOCTURNO": "tiempo_nocturno_min", "T. INSTRUM.": "tiempo_instrumentos_min", "T. TOTAL": "tiempo_total_min",
                              "LBS LLEGADA": "lbs_comb_llegada", "LBS USADO": "lbs_comb_usado", "TIEMPO PILOTOS": "tiempo_pilotos_min"})
        bloque_eliminar("libros_vuelo", [int(sel)], {int(sel): etiquetas[sel]}, u, "CONTABILIDAD", f"sop_dl_{sel}")
    else:
        tiq = db.df_tiquetes(desde, hasta)
        if tiq.empty:
            U.vacio("⛽", "Sin tiquetes en el periodo", "")
            return
        etiquetas = {int(r.id): f"{r.fecha_consumo} · {r.matricula} · {r.recibo} · {R.a_float(r.galones, 0):,.1f} gal" for r in tiq.itertuples()}
        sel = st.selectbox("Tiquete", list(etiquetas), format_func=etiquetas.get, key="sop_tiq")
        fila = tiq[tiq["id"] == sel].iloc[0]
        c1, c2 = st.columns([1, 1.4], gap="large")
        with c1:
            visor(fila["ruta_archivo"])
        with c2:
            vt = db.vista_tiquetes(tiq[tiq["id"] == sel])
            vt = a_objeto(vt, ["FECHA", "HORA", "ESTACION", "MATRICULA", "RECIBO", "BOLETO", "PRODUCTO", "PILOTO", "OBSERVACION",
                               "CARGADO POR", "ORIGEN CARGA", "SOPORTE"])
            U.titulo("Datos del tiquete (editables con motivo)")
            editor_auditado(vt, key=f"sop_tq_{sel}", tabla="combustible_tiquetes", modulo="CONTABILIDAD", usuario=u, mapa=MAPA_TIQUETES,
                            column_config={"GALONES": st.column_config.NumberColumn(format="%.1f"),
                                           "VALOR UNIT": st.column_config.NumberColumn(format="$ %d"),
                                           "VALOR TOTAL": st.column_config.NumberColumn(format="$ %d"),
                                           "PRODUCTO": st.column_config.SelectboxColumn(options=R.PRODUCTOS)})
            bloque_eliminar("combustible_tiquetes", [int(sel)], {int(sel): etiquetas[sel]}, u, "CONTABILIDAD", f"sop_tqd_{sel}")
    p_ini, p_fin = desde.strftime("%Y%m%d"), hasta.strftime("%Y%m%d")
    liq, det = db.datos_liquidacion(desde, hasta, desde.strftime("%Y-%m"))
    aud = db.df_auditoria(desde, hasta)
    st.download_button("⬇️ Excel profesional (Liquidación · Detalle Vuelos · Combustible · Auditoría Cambios)",
                       X.excel_liquidacion(liq, det, db.vista_tiquetes(db.df_tiquetes(desde, hasta)), aud, f"{desde} a {hasta}", u),
                       f"Moon_Contabilidad_{p_ini}_{p_fin}.xlsx", XLSX, key="sop_dl")

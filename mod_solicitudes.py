# -*- coding: utf-8 -*-
"""
Moon Aerolínea · PQRS y solicitudes de compra (mod_solicitudes.py)

Para qué sirve: radicar una petición, queja, reclamo, sugerencia o tarea para otra área, y pedir una compra.
Cada solicitud tiene número (PQRS-2026-0001 o COMPRA-2026-0001), fecha que no se puede cambiar y un historial de estados.
Quien atiende responde, cambia el estado y, si hace falta, la convierte en una tarea con enlace al número.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

import database as db
import datos_v5 as DV
import exports as X
import rules_engine as R
import rules_v5 as RV
import ui_styles as U
import vision_ocr as V
from ui_comun import XLSX, _tabla, flash, guardar_con_clausula

ETIQUETA = {"PQRS": "PQRS", "COMPRA": "compra"}


def modulo_solicitudes(u, familia="PQRS"):
    clave = "solicitudes" if familia == "PQRS" else "compras"
    U.encabezado(clave)
    tipos = [t["nombre"] for t in db.consulta("SELECT nombre FROM tipos_solicitud WHERE activo=1 AND familia=? ORDER BY id", (familia,))]
    t1, t2, t3 = st.tabs(["➕ Nueva " + ETIQUETA[familia], "📋 Mis solicitudes", "📥 Atender"])
    with t1:
        _nueva(u, familia, tipos)
    with t2:
        _mias(u, familia)
    with t3:
        _atender(u, familia)


def _nueva(u, familia, tipos):
    if not tipos:
        st.info("Gerencia debe crear los tipos de solicitud en Configuración.")
        return
    areas = db.areas_empresa()
    with st.form(f"nueva_{familia}", border=True):
        c1, c2 = st.columns(2)
        tipo = c1.selectbox("Tipo", tipos, key=f"tp_{familia}")
        area = c2.selectbox("Área que debe responder", areas, key=f"ar_{familia}") if familia == "PQRS" else "COMPRAS"
        asunto = st.text_input("¿Qué necesita? (asunto corto)", max_chars=200, key=f"as_{familia}")
        descripcion = st.text_area("Explique el motivo con sus palabras", height=130, key=f"de_{familia}",
                                   placeholder="Qué pasó, desde cuándo y por qué lo necesita.")
        c3, c4, c5 = st.columns(3)
        urgencia = c3.selectbox("Urgencia", ["NORMAL", "ALTA", "URGENTE"], key=f"ur_{familia}")
        cantidad = c4.text_input("Cantidad (solo compras)", key=f"ca_{familia}") if familia == "COMPRA" else None
        requerida = c5.date_input("¿Para cuándo la necesita?", None, key=f"fr_{familia}", format="DD/MM/YYYY")
        adjuntos = st.file_uploader("Soportes (opcional: fotos o PDF)", accept_multiple_files=True, type=["pdf", "jpg", "jpeg", "png", "webp"],
                                    key=f"ad_{familia}")
        enviar = st.form_submit_button("Enviar solicitud", type="primary")
    if enviar:
        adj = [(a.name, a.getvalue(), a.name.rsplit(".", 1)[-1].lower()) for a in adjuntos or []]
        ok, msg = DV.crear_solicitud(u, tipo, area if familia == "PQRS" else "COMPRAS", asunto, descripcion, urgencia, cantidad,
                                     requerida, adj)
        flash(f"Radicado {msg}. Guárdelo: con este número puede seguir su solicitud." if ok else "", [] if ok else [msg])
        if ok:
            st.rerun()


def _mias(u, familia):
    df = DV.df_solicitudes("s.solicitante_cedula=? AND s.familia=?", (u["cedula"], familia))
    if df.empty:
        U.vacio("📋", "Aún no ha radicado nada", "Use la pestaña «Nueva» para empezar.")
        return
    for r in df.to_dict("records"):
        with st.container(border=True):
            st.markdown(f"**{RV.ICONO_SOL.get(r['estado'], '')} {r['radicado']}** · {r['tipo']} · {r['asunto']}")
            st.caption(f"Radicado el {str(r['fecha_radicado'])[:16].replace('T', ' ')} · Estado: {r['estado']}"
                       + (f" · Responde: {r['area_destino']}" if r.get("area_destino") and familia == 'PQRS' else ""))
            if R.texto(r.get("respuesta")):
                st.info("Respuesta: " + r["respuesta"])
            with st.expander("Historial"):
                st.dataframe(pd.DataFrame(DV.eventos(r["id"])).drop(columns=["id", "solicitud_id"], errors="ignore"),
                             hide_index=True, width="stretch")


def _atender(u, familia):
    if familia == "COMPRA" and not (db.puede(u, "compras_aprobar", R.EDITAR) or db.puede(u, "compras", R.EDITAR) or u.get("maestro")):
        st.info("Esta bandeja es para quien aprueba o gestiona compras.")
        return
    if familia == "PQRS" and not (db.puede(u, "pqrs", R.EDITAR) or u.get("maestro")):
        st.info("Esta bandeja es para quienes atienden solicitudes de su área.")
        return
    df = DV.df_solicitudes("s.familia=?", (familia,))
    if df.empty:
        U.vacio("📥", "Nada por atender", "Aquí aparecen las solicitudes que le llegan a su área.")
        return
    if familia == "PQRS" and not u.get("maestro"):
        df = df[df["area_destino"] == u.get("area")]
    estados = st.segmented_control("Ver", ["Abiertas", "Todas"], default="Abiertas", key=f"at_f_{familia}", required=True)
    if estados == "Abiertas":
        df = df[~df["estado"].isin(RV.CERRADOS)]
    if df.empty:
        st.caption("No hay solicitudes abiertas.")
        return
    vista = pd.DataFrame({"": df["estado"].map(lambda e: RV.ICONO_SOL.get(e, "")), "RADICADO": df["radicado"], "TIPO": df["tipo"],
                          "SOLICITANTE": df["solicitante_nombre"], "ASUNTO": df["asunto"], "ESTADO": df["estado"],
                          "DÍAS HÁBILES": df["dias"], "FUERA DE TIEMPO": df["atrasada"].map(lambda x: "⚠️ Sí" if x else "")})
    _tabla(vista, hide_index=True, width="stretch", height=300)
    st.download_button("⬇️ Descargar Excel", X.tabla(vista, familia), f"Moon_{familia.title()}_{db.hoy():%Y%m%d}.xlsx", XLSX, key=f"at_dl_{familia}")
    etiquetas = {int(r.id): f"{r.radicado} · {r.asunto}" for r in df.itertuples()}
    sid = st.selectbox("Abrir una solicitud", list(etiquetas), format_func=etiquetas.get, key=f"at_sel_{familia}")
    s = db.consulta("SELECT * FROM solicitudes WHERE id=?", (int(sid),))[0]
    st.markdown(f"**{s['asunto']}**")
    st.write(s["descripcion"] or "")
    for a in DV.adjuntos(sid):
        raw = V.leer_evidencia(a["ruta"])
        if raw:
            st.download_button(f"📎 {a['nombre']}", raw, a["nombre"], key=f"adj_{a['id']}")
    if not DV.puede_atender(u, s):
        st.caption("Su permiso es solo de lectura en esta solicitud.")
        return
    siguientes = [e for e in RV.FLUJO[familia].get(s["estado"], ())]
    if siguientes:
        c1, c2 = st.columns([1, 2])
        nuevo = c1.selectbox("Nuevo estado", siguientes, key=f"at_nuevo_{sid}")
        com = c2.text_input("Respuesta o comentario (obligatorio si cierra)", key=f"at_com_{sid}")
        pulsado, _ = guardar_con_clausula(u, f"at_go_{sid}", f"Cambiar a {nuevo}", motivo=False)
        if pulsado:
            ok, msg = DV.cambiar_estado(u, int(sid), nuevo, com)
            flash(msg if ok else "", [] if ok else [msg])
            st.rerun()
    if familia == "PQRS":
        with st.expander("Asignar responsable o crear una tarea"):
            per = db.consulta("SELECT cedula, nombre FROM usuarios WHERE activo=1 ORDER BY nombre")
            ced = st.selectbox("Responsable", [p["cedula"] for p in per], format_func=lambda c: next(p["nombre"] for p in per if p["cedula"] == c),
                               key=f"at_res_{sid}")
            if st.button("Asignar responsable", key=f"at_asig_{sid}"):
                ok, msg = DV.asignar_responsable(u, int(sid), ced)
                flash(msg if ok else "", [] if ok else [msg])
                st.rerun()
            if st.button("Convertir en tarea (en Mis metas)", key=f"at_tar_{sid}"):
                ok, msg = DV.solicitud_a_tarea(u, s, ced, None)
                flash(msg if ok else "", [] if ok else [msg])
                st.rerun()

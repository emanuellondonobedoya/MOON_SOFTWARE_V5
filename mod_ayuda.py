# -*- coding: utf-8 -*-
"""
Moon Aerolínea · Ayuda y MIA (mod_ayuda.py)

Para qué sirve: explicar cada módulo con palabras sencillas y responder dudas. MIA (Moon Inteligencia Artificial) solo usa
los textos de ayuda y los módulos que la persona puede usar; no ve datos de negocio. Tiene un límite diario por persona.
"""
from __future__ import annotations

import streamlit as st

import database as db
import datos_v5 as DV
import rules_engine as R
import textos as TX
import ui_styles as U
import vision_ocr as V
from ui_comun import flash

# Módulo → clave de permiso/menú que lo habilita (los que no aparecen, MIA no los explica)
VISIBLE = {"inicio": lambda u: True, "pilotos": lambda u: db.puede(u, "pilotos"), "operaciones": lambda u: db.puede(u, "operaciones"),
           "contabilidad": lambda u: db.puede(u, "contabilidad"), "bolsa": lambda u: db.puede(u, "bolsa"), "cxp": lambda u: db.puede(u, "cxp"),
           "licencias": lambda u: db.puede(u, "licencias"), "solicitudes": lambda u: True, "compras": lambda u: True,
           "buzon": lambda u: True, "directorio": lambda u: True, "okr": lambda u: True, "equipo": lambda u: bool(u.get("director") or u.get("maestro")),
           "tablero": lambda u: db.puede(u, "tablero"), "gerencia": lambda u: db.puede(u, "gerencia"), "cuenta": lambda u: True,
           "ayuda": lambda u: True, "oma": lambda u: db.puede(u, "oma")}


def modulo_ayuda(u):
    U.encabezado("ayuda")
    claves = [k for k, f in VISIBLE.items() if f(u) and k in TX.MODULOS and k not in ("ayuda",)]
    t1, t2 = st.tabs(["💬 Preguntarle a MIA", "📘 Guía de cada módulo"])
    with t2:
        buscar = st.text_input("Buscar en la guía", key="ay_bus")
        for k in claves:
            m = TX.MODULOS[k]
            if buscar and buscar.lower() not in (m["titulo"] + m["para_que"]).lower():
                continue
            with st.expander(f"{m['icono']} {m['titulo']}"):
                st.write(m["para_que"])
                st.caption("Lo usa: " + m["quien"])
                for i, paso in enumerate(m["pasos"], 1):
                    st.markdown(f"{i}. {paso}")
                for nombre, donde, que in m["funciones"]:
                    st.markdown(f"- **{nombre}** → *{donde}*. {que}")
        st.markdown("**Palabras técnicas**")
        for k, v in TX.GLOSARIO.items():
            st.markdown(f"- **{k}**: {v}")
    with t1:
        _mia(u, claves)


def _mia(u, claves):
    cupo = DV.cupo_mia(u["cedula"])
    st.caption(f"Puede hacer {cupo} pregunta(s) más con IA hoy. Las demás respuestas salen de la guía, sin costo.")
    pregunta = st.text_input("Escriba su pregunta, con sus palabras", key="mia_q", max_chars=500,
                             placeholder="Ej.: ¿dónde descargo el archivo para la Aerocivil?")
    if not pregunta.strip():
        return
    texto_guia = TX.texto_ayuda(claves)
    con_ia = cupo > 0 and V.ia_disponible()[0]
    if con_ia:
        with st.spinner("MIA está revisando la guía…"):
            resp, err = V.preguntar_ia(
                "Eres MIA, la asistente de Moon Aerolínea. Responde en español sencillo, en pocos pasos, usando SOLO la guía. "
                "Si la guía no alcanza, di que no lo sabes y sugiere crear una PQRS. No pidas ni des datos personales. "
                "Guía:\n" + texto_guia, [{"role": "user", "content": pregunta}], max_tokens=500)
        respuesta = resp or err or "No pude responder ahora."
    else:
        respuesta = _buscar_en_guia(pregunta, claves)
    pid = DV.registrar_pregunta_mia(u["cedula"], "ayuda", pregunta, con_ia)
    st.markdown(respuesta)
    c1, c2, c3 = st.columns([1, 1, 4])
    if c1.button("👍 Me sirvió", key=f"mia_ok_{pid}"):
        DV.calificar_mia(pid, True)
        flash("¡Gracias!")
    if c2.button("👎 No me sirvió", key=f"mia_no_{pid}"):
        DV.calificar_mia(pid, False)
        flash("Gracias. Si quiere, cree una PQRS con su pregunta.")


def _buscar_en_guia(pregunta, claves) -> str:
    q = R.sin_tildes(pregunta).lower()
    palabras = [p for p in q.split() if len(p) > 3]
    mejores = []
    for k in claves:
        m = TX.MODULOS[k]
        texto = R.sin_tildes(" ".join([m["titulo"], m["para_que"], " ".join(f[0] + " " + f[1] + " " + f[2] for f in m["funciones"])])).lower()
        puntos = sum(texto.count(p) for p in palabras)
        if puntos:
            mejores.append((puntos, k))
    if not mejores:
        return ("No encontré eso en la guía. Puede crear una **PQRS** en «PQRS · Mis solicitudes» con su pregunta, y el equipo le responde.")
    _, k = max(mejores)
    m = TX.MODULOS[k]
    pasos = "\n".join(f"{i}. {p}" for i, p in enumerate(m["pasos"], 1))
    return f"Le puede servir **{m['icono']} {m['titulo']}**: {m['para_que']}\n\n{pasos}"

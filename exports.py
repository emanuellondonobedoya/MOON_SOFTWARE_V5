# -*- coding: utf-8 -*-
"""
Moon Aerolínea · Exportaciones Excel (exports.py)

  * Libros con formato corporativo (encabezados azul marino, filtros, paneles fijos, anchos, formatos COP/galones).
  * Archivo para la Aerocivil: 27 columnas (A..AA) con el formato de la hoja MES (MO-A3-013) y los códigos como texto
    (DDMMAAAA, HHMM) para no perder ceros a la izquierda.
  * Consolidados diario / mensual / anual con portada de trazabilidad (hash SHA-256 de la instantánea).
  * Liquidación de pilotos y reportes de auditoría.
Protección contra inyección de fórmulas: todo texto que empiece por = + - @ se escribe como texto literal.
"""
from __future__ import annotations

import io
import math
from datetime import date, datetime
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.properties import PageSetupProperties

import rules_engine as R
import rules_v5 as RV

NAVY, BLUE, GOLD, RED, GRIS = "0B1D33", "356B9A", "C9A96E", "B83A32", "F4F7FB"
_BORDE = Border(bottom=Side(style="thin", color="DDE5EE"))
_FMT_COP = '"$" #,##0'
_FMT_GAL = '#,##0.0'
_FMT_ENT = '#,##0'


def _valor_seguro(v):
    if v is None:
        return None
    if hasattr(v, "item") and not isinstance(v, (str, bytes)):
        try:
            v = v.item()
        except (ValueError, AttributeError):
            pass
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    if isinstance(v, pd.Timestamp):
        return None if pd.isna(v) else v.to_pydatetime()
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(v, (list, dict, tuple, set)):
        return str(v)
    return v


def _escribir_celda(ws, fila, col, v, texto=False):
    v = _valor_seguro(v)
    celda = ws.cell(row=fila, column=col)
    if isinstance(v, str):
        celda.value = v
        celda.data_type = "s"          # jamás se interpreta como fórmula (=, +, -, @)
        if texto:
            celda.number_format = "@"
    else:
        celda.value = v
    return celda


def _formato_columna(nombre: str) -> str | None:
    n = str(nombre).upper()
    if any(k in n for k in ("VALOR", "COSTO", "COP", "PAGAR", "PRECIO", "INVERSI")):
        return _FMT_COP
    if "GAL" in n or "LBS" in n or "CARGA" in n or "KG" in n:
        return _FMT_GAL
    if n.startswith("MIN") or n in ("HORAS", "MIN", "TRAMOS", "PAX", "PASAJEROS A BORDO"):
        return _FMT_ENT
    return None


def escribir_hoja(ws, df: pd.DataFrame, titulo: str | None = None, subtitulo: str | None = None,
                  colores_encabezado: dict | None = None, columnas_texto: set | None = None, fila_inicio: int = 1):
    """Escribe un DataFrame con formato corporativo. colores_encabezado: {nombre_columna: hex}."""
    columnas_texto = columnas_texto or set()
    colores_encabezado = colores_encabezado or {}
    f = fila_inicio
    if titulo:
        ws.cell(row=f, column=1, value=titulo).font = Font(bold=True, size=14, color=NAVY)
        f += 1
    if subtitulo:
        c = ws.cell(row=f, column=1)
        c.value, c.data_type = subtitulo, "s"
        c.font = Font(italic=True, size=10, color="5F7087")
        f += 1
    if titulo or subtitulo:
        f += 1
    cab = f
    for j, col in enumerate(df.columns, 1):
        c = ws.cell(row=cab, column=j)
        c.value, c.data_type = str(col), "s"
        c.fill = PatternFill("solid", fgColor=colores_encabezado.get(col, NAVY))
        c.font = Font(bold=True, color="FFFFFF")
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[cab].height = 32
    formatos = {j: _formato_columna(col) for j, col in enumerate(df.columns, 1)}
    for i, fila in enumerate(df.itertuples(index=False, name=None), cab + 1):
        for j, v in enumerate(fila, 1):
            col = df.columns[j - 1]
            celda = _escribir_celda(ws, i, j, v, texto=col in columnas_texto)
            if formatos[j] and isinstance(celda.value, (int, float)) and col not in columnas_texto:
                celda.number_format = formatos[j]
            celda.border = _BORDE
    ws.freeze_panes = ws.cell(row=cab + 1, column=1)
    if len(df.columns):
        ws.auto_filter.ref = f"A{cab}:{get_column_letter(len(df.columns))}{max(cab, cab + len(df))}"
    for j, col in enumerate(df.columns, 1):
        muestras = [len(str(col))] + [len(str(v)) for v in df.iloc[:300, j - 1].tolist() if v is not None]
        ws.column_dimensions[get_column_letter(j)].width = min(max(max(muestras) + 2, 9), 48)
    return cab


def libro(hojas: dict, portada: dict | None = None) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    if portada:
        _portada(wb, portada)
    for nombre, df in hojas.items():
        ws = wb.create_sheet(_nombre_hoja(nombre))
        if df is None or (isinstance(df, pd.DataFrame) and df.empty and len(df.columns) == 0):
            df = pd.DataFrame({"INFORMACIÓN": ["Sin registros en el periodo."]})
        escribir_hoja(ws, df)
    if not wb.sheetnames:
        wb.create_sheet("Vacío")
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _nombre_hoja(nombre: str) -> str:
    limpio = "".join(ch for ch in str(nombre) if ch not in '[]:*?/\\')
    return limpio[:31] or "Hoja"


def _portada(wb, datos: dict):
    ws = wb.create_sheet("Portada", 0)
    ws.sheet_view.showGridLines = False
    logo = Path(__file__).resolve().parent / "assets" / "logo_moon.png"
    logo = logo if logo.is_file() else logo.parent.parent / logo.name      # también sirve si el logo quedó suelto
    fila = 1
    if logo.is_file():
        try:
            from openpyxl.drawing.image import Image as XLImage
            img = XLImage(str(logo))
            img.width, img.height = 150, int(150 * img.height / img.width)
            ws.add_image(img, "B2")
            fila = 2 + int(img.height / 20) + 2   # filas de 20 px que ocupa el logo + respiro
        except Exception:
            fila = 2
    ws.cell(row=fila, column=2, value="Moon Aerolínea · El cielo nos une").font = Font(bold=True, size=16, color=NAVY)
    fila += 2
    for k, v in datos.items():
        a = ws.cell(row=fila, column=2, value=str(k))
        a.font = Font(bold=True, color="FFFFFF")
        a.fill = PatternFill("solid", fgColor=NAVY)
        a.alignment = Alignment(vertical="center")
        _escribir_celda(ws, fila, 3, v if not isinstance(v, (date, datetime)) else str(v))
        ws.cell(row=fila, column=3).fill = PatternFill("solid", fgColor=GRIS)
        fila += 1
    ws.column_dimensions["A"].width = 3
    ws.column_dimensions["B"].width = 30
    ws.column_dimensions["C"].width = 90


# ============================================================
# Archivo plano MO-A3-013
# ============================================================
_TEXTO_PLANO = {R.PLANO_HEADERS[c] for c in R.PLANO_TEXTO}


def _df_plano_export(df: pd.DataFrame, claves: list[str]) -> pd.DataFrame:
    out = pd.DataFrame()
    for c in claves:
        h = R.PLANO_HEADERS[c]
        serie = df[h] if h in df.columns else pd.Series([None] * len(df))
        if c == "nro_vuelo":
            serie = serie.map(lambda v: int(v) if R.solo_digitos(v) and str(R.solo_digitos(v)) == str(v).strip() else v)
        elif c in ("sillas_ofrecidas", "pax_bordo", "pax_transito", "nro"):
            serie = serie.map(lambda v: R.a_int(v))
        elif c in R.PLANO_NUMERICAS:
            serie = serie.map(lambda v: (lambda f: (int(f) if f is not None and float(f).is_integer() else f))(R.a_float(v)))
        out[h] = serie.values
    return out


_ANCHOS_MES = {"A": 3.7, "B": 5.3, "C": 5.1, "D": 7, "E": 12.7, "F": 8, "G": 9.4, "H": 8.6, "I": 11.4, "J": 8, "K": 7.7, "L": 9.4, "M": 9.4,
               "N": 12.4, "O": 11.4, "P": 9.4, "Q": 9.1, "R": 7.6, "S": 7, "T": 6.9, "U": 6.9, "V": 9.1, "W": 11.5, "X": 13, "Y": 12.8,
               "Z": 10.8, "AA": 10.8}
ROJO_FALTA = "FF5B5B"


def excel_plano_aerocivil(filas: list[dict], p: dict, columnas: list[str] | None = None) -> bytes:
    """
    Excel para la Aerocivil con el mismo formato de la hoja MES (MO-A3-013): 27 columnas A..AA, títulos en la fila 5 y un
    vuelo por fila desde la 6. Las celdas que faltan salen en rojo (en el oficial no debe quedar ninguna, salvo carga real).
    filas: registros del plano ya ordenados (R.ordenar_plano). columnas: claves a exportar (por defecto las 27).
    """
    claves = [c for c in R.PLANO_CLAVES if c in columnas] if columnas else R.PLANO_CLAVES
    dec = R.a_int(p.get("decimales_carga_kg_exporte"), 0) or 0
    wb = Workbook()
    ws = wb.active
    ws.title = "MES"
    fino, pelo = Side(style="thin"), Side(style="hair")
    caja, rejilla = Border(fino, fino, fino, fino), Border(pelo, pelo, pelo, pelo)
    azul, claro, rosa = (PatternFill("solid", fgColor=c) for c in ("8DB3E2", "DCE6F1", "FFE5E5"))
    rojo = PatternFill("solid", fgColor=ROJO_FALTA)
    centro = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Filas 1 a 3: título y datos del formato
    for r in (1, 2, 3):
        ws.row_dimensions[r].height = 19.95
        ws.merge_cells(start_row=r, end_row=r, start_column=26, end_column=27)
        for c in range(2, 28):
            ws.cell(row=r, column=c).border = caja
    ws.merge_cells("B1:F3")
    ws.merge_cells("G1:Y3")
    t = ws["G1"]
    t.value, t.font, t.alignment = "ALIMENTADOR RESUMEN DIARIO DE CUMPLIMIENTO SISTEMA PLANO", Font(name="Arial", bold=True, size=14), centro
    for celda, clave in (("Z1", "plano_codigo_formato"), ("Z2", "plano_revision"), ("Z3", "plano_fecha_formato")):
        _escribir_celda(ws, int(celda[1]), 26, R.texto(p.get(clave)) or None)
        ws[celda].font, ws[celda].alignment = Font(name="Arial", size=10), Alignment(horizontal="left", vertical="center")

    # Fila 4: empresa y periodo
    periodo = next((R.texto(f.get("fecha_mmaaaa")) for f in filas if f.get("fecha_mmaaaa")), "")
    ws.row_dimensions[4].height = 27.75
    for celda, valor, tam, relleno in (("E4", "Empresa:", 9, azul), ("F4", R.texto(p.get("plano_sigla"), "3CA"), 14, rosa),
                                       ("G4", "Fecha (MMYYYY)", 9, azul), ("H4", int(periodo[:2]) if periodo else None, 14, rosa),
                                       ("I4", int(periodo[2:]) if periodo else None, 14, rosa)):
        c = ws[celda]
        c.value, c.fill, c.alignment, c.font = valor, relleno, centro, Font(name="Calibri", bold=True, size=tam)
    ws["H4"].number_format = "00"
    for celda, valor in (("N4", periodo or None), ("Q4", "00")):
        c = ws[celda]
        c.value, c.number_format, c.fill, c.font, c.alignment = valor, "@", azul, Font(name="Calibri", size=11, color="8DB3E2"), centro

    # Fila 5: títulos
    ws.row_dimensions[5].height = 72
    for j, k in enumerate(claves, 1):
        letra = R.PLANO_LETRAS[k]
        c = ws.cell(row=5, column=j, value=R.PLANO_HEADERS[k])
        c.fill = claro if letra in ("E", "F", "Z", "AA") else azul
        c.font = Font(name="Calibri", bold=True, size=9, color="C00000" if k in R.PLANO_INTERNAS else "000000")
        c.alignment, c.border = centro, caja
        ws.column_dimensions[get_column_letter(j)].width = _ANCHOS_MES[letra]

    # Desde la fila 6: un vuelo por fila
    for n, f in enumerate(filas, 1):
        for j, k in enumerate(claves, 1):
            letra = R.PLANO_LETRAS[k]
            v = n if k == "nro" else _valor_seguro(f.get(k))
            if k == "carga_bordo":
                v = RV.redondear(v, dec)
            if k == "nro_vuelo" and R.solo_digitos(v) == R.texto(v) and R.texto(v):
                v = int(v)
            if k in R.PLANO_NUMERICAS and v is not None:
                x = R.a_float(v)
                v = None if x is None else int(x) if float(x).is_integer() else x
            texto = k in R.PLANO_TEXTO and k != "nro_vuelo"
            c = _escribir_celda(ws, n + 5, j, None if R.es_vacio(v) else (str(v) if texto else v), texto=texto)
            c.border = rejilla
            if letra in ("A", "B", "C", "D"):
                c.fill, c.font = azul, Font(name="Calibri", size=11, color="0000FF")
            else:
                c.font = Font(name="Calibri", size=11, color="C00000" if letra in ("Y", "Z", "AA") else "000000")
                if letra not in ("Z", "AA"):
                    c.fill = rosa
            if c.value is None and k != "carga_real":
                c.fill = rojo
    ws.freeze_panes = "A6"
    ws.auto_filter.ref = f"A5:{get_column_letter(len(claves))}{5 + len(filas)}"
    ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ============================================================
# Consolidados, liquidación y auditoría
# ============================================================
def nombre_consolidado(nivel: str, area: str, periodo: str) -> str:
    p = str(periodo)
    if nivel == "DIARIO":
        return f"Moon_Consolidado_Diario_{area}_{p.replace('-', '')}.xlsx"
    if nivel == "MENSUAL":
        return f"Moon_Historico_Mensual_{area}_{p.replace('-', '_')}.xlsx"
    return f"Moon_Historico_Anual_{area}_{p}.xlsx"


def excel_consolidado(nivel: str, area: str, periodo: str, hojas: dict, meta: dict | None, usuario: dict) -> bytes:
    meta = meta or {}
    portada = {"Documento": f"Consolidado {nivel.title()} · {area}", "Periodo": periodo,
               "Estado": meta.get("estado") or "ABIERTO (vista en vivo, no congelada)",
               "Registros": sum(len(d) for d in hojas.values()),
               "Cerrado por": f"{meta.get('cerrado_por_nombre') or ''} {meta.get('cerrado_por_cedula') or ''}".strip() or "—",
               "Fecha de cierre": meta.get("fecha_cierre") or meta.get("fecha_actualizacion") or "—",
               "Huella SHA-256 instantánea": meta.get("sha256") or "—",
               "Integridad verificada": ("Sí" if meta.get("integro") else "NO COINCIDE") if "integro" in meta else "—",
               "Generado por": f"{usuario.get('nombre')} · C.C. {usuario.get('cedula')}",
               "Generado el": datetime.now().strftime("%Y-%m-%d %H:%M")}
    if "Plano MO-A3-013" in hojas:
        hojas = dict(hojas)
        hojas["Plano MO-A3-013"] = _df_plano_export(hojas["Plano MO-A3-013"], R.PLANO_CLAVES)
    return libro(hojas, portada)


def excel_liquidacion(liq: pd.DataFrame, detalle: pd.DataFrame, combustible: pd.DataFrame, auditoria: pd.DataFrame,
                      periodo: str, usuario: dict, por_vuelo: pd.DataFrame | None = None, diario: pd.DataFrame | None = None) -> bytes:
    """Liquidación del mes con las mismas hojas del Excel de Contabilidad (ACUMULADO POR VUELO y ACUMULADO DIARIO)."""
    portada = {"Documento": "Liquidación de horas y honorarios de tripulación", "Periodo": periodo,
               "Generado por": f"{usuario.get('nombre')} · C.C. {usuario.get('cedula')}",
               "Generado el": datetime.now().strftime("%Y-%m-%d %H:%M"),
               "Nota": "Celda en blanco = dato que falta. Los ajustes a mano están en la hoja 'Cambios'."}
    det = detalle.drop(columns=[c for c in detalle.columns if str(c).startswith("_") or c in ("TRAMO_ID", "LIBRO_ID")], errors="ignore")
    hojas = {"LIQUIDACIÓN": liq.drop(columns=["CLAVE"], errors="ignore"), "DETALLE DE VUELOS": det}
    if por_vuelo is not None:
        hojas["ACUMULADO POR VUELO"] = por_vuelo
    if diario is not None:
        hojas["ACUMULADO DIARIO"] = diario
    return libro({**hojas, "Combustible": combustible, "Cambios": auditoria}, portada)


def excel_auditoria(ambito: str, desde, hasta, hallazgos: pd.DataFrame, historial: pd.DataFrame, resumen: str,
                    usuario: dict) -> bytes:
    portada = {"Documento": f"Informe de auditoría · {ambito}", "Periodo": f"{desde} a {hasta}",
               "Hallazgos": len(hallazgos), "Ejecutada por": f"{usuario.get('nombre')} · C.C. {usuario.get('cedula')}",
               "Fecha": datetime.now().strftime("%Y-%m-%d %H:%M")}
    lineas = [l for l in (resumen or "").splitlines() if l.strip()] or ["Sin resumen."]
    return libro({"Resumen IA": pd.DataFrame({"RESUMEN Y RECOMENDACIONES": lineas}), "Hallazgos": hallazgos,
                  "Historial Responsables": historial}, portada)


# ============================================================
# Versión 4 · Siigo, OKR/KPI, conciliación a 3 vías y plantillas
# ============================================================
def excel_siigo(encabezados: list[str], filas: list[list], avisos: list[str], periodo: str, usuario: dict) -> bytes:
    """Hoja 'Comprobantes' lista para 'Subir desde Excel' en Siigo (sin portada para no mover la fila de encabezados)
    y una hoja aparte de validación. Fechas DD/MM/AAAA y cuentas/terceros como texto."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Comprobantes"
    texto_cols = {i for i, h in enumerate(encabezados, 1)
                  if any(k in R.sin_tildes(h).lower() for k in ("cuenta", "tercero", "identificacion", "nit", "centro", "fecha",
                                                               "comprobante", "sucursal"))}
    for j, h in enumerate(encabezados, 1):
        c = ws.cell(row=1, column=j)
        c.value, c.data_type = h, "s"
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=NAVY)
        ws.column_dimensions[get_column_letter(j)].width = max(14, min(45, len(h) + 4))
    for i, fila in enumerate(filas, 2):
        for j, v in enumerate(fila, 1):
            if j in texto_cols and v is not None and not isinstance(v, str):
                v = str(int(v)) if isinstance(v, float) and float(v).is_integer() else str(v)
            celda = _escribir_celda(ws, i, j, v, texto=j in texto_cols)
            if isinstance(celda.value, (int, float)) and j not in texto_cols:
                celda.number_format = "0.00"
    ws.freeze_panes = "A2"
    wv = wb.create_sheet("Validación")
    filas_v = [["Periodo", R.nombre_periodo(periodo)], ["Líneas", len(filas)],
               ["Generado por", f"{usuario.get('nombre')} · C.C. {usuario.get('cedula')}"],
               ["Generado el", datetime.now().strftime("%Y-%m-%d %H:%M")],
               ["Importante", "Verifique que el orden y los nombres de columnas coincidan con la plantilla que descarga su Siigo."]]
    filas_v += [["Aviso", a] for a in (avisos or ["Sin avisos: comprobantes cuadrados y con datos completos."])]
    for i, (k, v) in enumerate(filas_v, 1):
        _escribir_celda(wv, i, 1, k).font = Font(bold=True, color=NAVY)
        _escribir_celda(wv, i, 2, v)
    wv.column_dimensions["A"].width, wv.column_dimensions["B"].width = 18, 110
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def excel_desempeno(resumen: pd.DataFrame, detalle: dict, periodo: str, usuario: dict) -> bytes:
    portada = {"Documento": "Tablero de desempeño · OKR y KPI", "Periodo": R.nombre_periodo(periodo),
               "Personas": len(resumen), "Generado por": f"{usuario.get('nombre')} · C.C. {usuario.get('cedula')}",
               "Generado el": datetime.now().strftime("%Y-%m-%d %H:%M"),
               "Nota": "Puntaje 0-100 ponderado con los componentes disponibles (OKR, KPI, tareas y valoración del director)."}
    hojas = {"Desempeño": resumen}
    hojas.update({k: v for k, v in (detalle or {}).items() if isinstance(v, pd.DataFrame)})
    return libro(hojas, portada)


def plantilla_itinerario() -> bytes:
    """Plantilla vacía para cargar la programación de vuelos desde Excel."""
    df = pd.DataFrame(columns=["FECHA (DD/MM/AAAA)", "MATRICULA", "VUELO", "ORIGEN", "DESTINO", "SALIDA (HH:MM)",
                               "LLEGADA (HH:MM)", "TIPO (R/A/C)", "NOTAS"])
    return libro({"Itinerario": df})


# ============================================================
# Versión 5 · tablas sueltas, plantillas, colores y PDF
# ============================================================
def tabla(df: pd.DataFrame, hoja="Datos", texto: set | None = None) -> bytes:
    """Una tabla en una sola hoja con los títulos en la fila 1: el mismo archivo sirve para volver a cargarlo."""
    wb = Workbook()
    ws = wb.active
    ws.title = _nombre_hoja(hoja)
    escribir_hoja(ws, df, columnas_texto=texto or set())
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


COLOR_LICENCIA = {"VENCIDA": "595F69", "URGENTE": "F4B6B0", "PRÓXIMA": "FBE3A6", "VIGENTE": "BFE5CB", "SIN FECHA": "E4E8EE"}


def excel_licencias(df: pd.DataFrame, columna="ESTADO") -> bytes:
    """Licencias con la fila del color de su semáforo."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Licencias y cursos"
    cab = escribir_hoja(ws, df)
    if columna in df.columns:
        for i, est in enumerate(df[columna].tolist(), cab + 1):
            color = COLOR_LICENCIA.get(str(est))
            for j in range(1, len(df.columns) + 1) if color else ():
                c = ws.cell(row=i, column=j)
                c.fill = PatternFill("solid", fgColor=color)
                c.font = Font(color="FFFFFF" if est == "VENCIDA" else "1B2430")
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def pdf_tabla(titulo: str, subtitulo: str, resumen: list[tuple[str, str]], df: pd.DataFrame, derecha: set | None = None) -> bytes:
    """Informe en PDF: título, cifras principales y una tabla (títulos repetidos en cada hoja)."""
    from html import escape

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    buf = io.BytesIO()
    ancho = landscape(A4)[0] - 56
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=28, rightMargin=28, topMargin=28, bottomMargin=30, title=titulo,
                            author="Moon Aerolínea")
    marino, gris = colors.HexColor("#" + NAVY), colors.HexColor("#5F7087")
    h1 = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=marino)
    h2 = ParagraphStyle("s", fontName="Helvetica", fontSize=9, leading=12, textColor=gris)
    cel = ParagraphStyle("c", fontName="Helvetica", fontSize=7.5, leading=9)
    num = ParagraphStyle("n", parent=cel, alignment=2)
    enc = ParagraphStyle("e", parent=cel, fontName="Helvetica-Bold", textColor=colors.white)
    partes = [Paragraph(escape(titulo), h1), Paragraph(escape(subtitulo), h2), Spacer(1, 8)]
    if resumen:
        partes += [Table([[Paragraph(escape(k), h2) for k, _ in resumen], [Paragraph(f"<b>{escape(v)}</b>", cel) for _, v in resumen]],
                         colWidths=[ancho / len(resumen)] * len(resumen),
                         style=TableStyle([("BOX", (0, 0), (-1, -1), .5, colors.HexColor("#DDE5EE")), ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F4F7FB"))])),
                   Spacer(1, 10)]
    derecha = derecha or set()
    datos = [[Paragraph(escape(str(c)), enc) for c in df.columns]]
    for fila in df.itertuples(index=False, name=None):
        datos.append([Paragraph(escape("" if _valor_seguro(v) is None else str(v)), num if c in derecha else cel) for c, v in zip(df.columns, fila)])
    pesos = [max(6, min(34, max([len(str(c))] + [len(str(v)) for v in df[c].tolist()[:200]]))) for c in df.columns]
    partes.append(Table(datos, repeatRows=1, colWidths=[ancho * x / sum(pesos) for x in pesos], style=TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), marino), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7F9FC")]),
        ("LINEBELOW", (0, 1), (-1, -1), .25, colors.HexColor("#DDE5EE"))])))

    def pie(lienzo, d):
        lienzo.setFont("Helvetica", 7.5)
        lienzo.setFillColor(gris)
        lienzo.drawString(28, 16, "Moon Aerolínea")
        lienzo.drawRightString(landscape(A4)[0] - 28, 16, f"Página {d.page}")
    doc.build(partes, onFirstPage=pie, onLaterPages=pie)
    return buf.getvalue()


def plano_banco(filas: list[dict], plantilla: dict) -> bytes:
    """Archivo de pagos para el banco según la plantilla (columnas y separador) que se edita en Configuración."""
    sep = str(plantilla.get("separador") or ";")
    cols = plantilla.get("columnas") or ["nit", "proveedor", "valor"]

    def limpio(c, v):
        if c == "valor":
            return f"{float(v or 0):.2f}"
        return "" if v is None else str(v).replace(sep, " ").replace("\n", " ").replace("\r", " ").strip()
    lineas = [sep.join(cols)] + [sep.join(limpio(c, f.get(c)) for c in cols) for f in filas]
    return ("\r\n".join(lineas) + "\r\n").encode("utf-8-sig")

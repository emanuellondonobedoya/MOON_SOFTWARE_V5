# -*- coding: utf-8 -*-
"""
Migración de Moon Aerolínea versión 4 a versión 5. Seguro de correr más de una vez.

Qué hace:
  1. Hace una copia de seguridad de la base de datos actual (carpeta respaldos/, nombre con fecha).
  2. Cuenta los registros de cada tabla ANTES del cambio.
  3. Aplica el esquema v5 (crea tablas nuevas, agrega columnas nuevas, siembra parámetros).
  4. Cuenta de nuevo y compara. Si alguna tabla pierde registros o desaparece, SE DETIENE
     y no deja la base modificada: restaura la copia de seguridad.

Uso (desde la carpeta del proyecto):
    python3 migrar_v4_a_v5.py                 # usa la base de MOON_DATA_DIR (o ./data)
    python3 migrar_v4_a_v5.py --data /ruta    # indica otra carpeta de datos
    python3 migrar_v4_a_v5.py --solo-contar   # no cambia nada; solo muestra conteos
"""
from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path


def _conteos(ruta: Path) -> dict[str, int]:
    """Número de registros por tabla (solo tablas de usuario)."""
    con = sqlite3.connect(ruta)
    try:
        tablas = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        return {t: con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tablas}
    finally:
        con.close()


def _imprimir(titulo: str, antes: dict[str, int], despues: dict[str, int] | None = None) -> None:
    print(f"\n{titulo}")
    print(f"  {'Tabla':36s} {'Antes':>10s} {'Después':>10s}")
    for t in sorted(set(antes) | set(despues or {})):
        a = antes.get(t, "—")
        d = (despues or {}).get(t, "—")
        marca = "  ⚠ PERDIDA" if isinstance(a, int) and isinstance(d, int) and d < a else ""
        print(f"  {t:36s} {str(a):>10s} {str(d):>10s}{marca}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", help="Carpeta de datos (por defecto MOON_DATA_DIR o ./data)")
    ap.add_argument("--solo-contar", action="store_true", help="Solo mostrar conteos, sin cambiar nada")
    args = ap.parse_args()

    if args.data:
        os.environ["MOON_DATA_DIR"] = str(Path(args.data).expanduser().resolve())
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import database as db  # noqa: E402  (importar después de fijar MOON_DATA_DIR)

    ruta = db.DB_PATH
    if not ruta.exists():
        print(f"No existe la base de datos en {ruta}. Si es una instalación nueva, no hace falta migrar: "
              "basta con ejecutar la aplicación.")
        return 0

    antes = _conteos(ruta)
    _imprimir(f"Base actual: {ruta}", antes)
    if args.solo_contar:
        return 0

    respaldos = db.RESPALDOS_DIR
    respaldos.mkdir(parents=True, exist_ok=True)
    copia = respaldos / f"antes_v5_{datetime.now():%Y%m%d_%H%M%S}.db"
    shutil.copy2(ruta, copia)
    print(f"\nCopia de seguridad creada: {copia.name}")

    try:
        info = db.init_db()
    except Exception as exc:  # noqa: BLE001
        print(f"\n✖ La migración falló: {exc}\nNo se modificó nada útil: la copia de seguridad está en {copia}.")
        return 1

    despues = _conteos(ruta)
    _imprimir("Después de la migración", antes, despues)
    perdidas = [t for t, n in antes.items() if despues.get(t, -1) < n]
    if perdidas:
        print("\n✖ DETENIDO: estas tablas perdieron registros o desaparecieron: " + ", ".join(perdidas))
        print("  Restaurando la copia de seguridad…")
        for suf in ("-wal", "-shm"):
            Path(str(ruta) + suf).unlink(missing_ok=True)
        shutil.copy2(copia, ruta)
        print("  Base restaurada a su estado anterior. Avise al equipo técnico con esta salida.")
        return 2

    print("\n✔ Migración correcta. Ninguna tabla perdió registros.")
    print(f"  Catálogo importado: {info.get('catalogo_importado', 0)} vuelos · "
          f"aeronaves importadas: {info.get('aeronaves_importadas', 0)}")
    print("  La bitácora queda APAGADA por defecto (Gerencia la puede encender en Gerencia → Historial de cambios).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# Moon Aerolínea · Núcleo de Operaciones, Contabilidad y Gobernanza · Versión 5

Aplicación en Streamlit con base de datos SQLite y lectura de documentos con Claude (visión) opcional.

## 1. Qué hay en esta versión

- **Subir documentos**: Recibo de combustible, Manifiesto de vuelo y Libro de vuelo, por imagen o PDF (varias páginas), o llenados a mano.
- **Archivo Aerocivil**: plano de 27 columnas (formato MES), con carga en kg (BODEGA PPAL CARGA + POD, convertido de lb).
- **Liquidación de pilotos** según tiempo de ruta, con descargas en Excel.
- **Bolsa de combustible**, **cuentas por pagar**, **licencias y cursos**.
- **PQRS**, **solicitudes de compra**, **buzón anónimo de quejas y denuncias**.
- **Directorio y organigrama**, **modo oscuro por persona** (cada quien lo activa en *Mi perfil*).
- **Historial de cambios (bitácora)**: viene **apagado**. Gerencia lo enciende en *Gerencia → Historial de cambios*. Lo que se borra por rango de fechas va a una **papelera** que conserva los registros N días (parámetro, 30 por defecto) y se puede recuperar.
- **Módulos encendidos/apagados** desde *Gerencia → Módulos encendidos*. Apagar un módulo no borra sus datos.

## 2. Estructura de archivos

Todos los archivos están en la misma carpeta (plana) porque así se suben a GitHub sin crear subcarpetas.

| Archivo | Para qué sirve |
|---|---|
| `app.py` | Menú principal. Solo reparte cada pantalla a su módulo. |
| `mod_*.py` | Una pantalla por archivo: `mod_captura` (subir documentos), `mod_operaciones`, `mod_contabilidad`, `mod_bolsa`, `mod_cxp`, `mod_licencias`, `mod_solicitudes`, `mod_buzon`, `mod_gerencia`, `mod_tablero`, `mod_personas`, `mod_ayuda`, `mod_oma`, … |
| `database.py` | Base de datos, permisos, bitácora, respaldos. |
| `rules_engine.py`, `rules_v5.py` | Reglas de negocio (cálculos, validaciones, semáforos, flujos). Sin pantallas. |
| `datos_v5.py` | Consultas y acciones de los módulos nuevos. |
| `esquema_v5.py` | Tablas, columnas, rutas, flota, proveedores, tipos de solicitud y parámetros. |
| `textos.py` | **Único lugar** donde están los textos de ayuda, glosario y mensajes. |
| `lector_pdf.py` | Lectura de manifiestos en PDF (sin IA) y separación de páginas. |
| `exports.py` | Todos los Excel y PDF que se descargan. |
| `vision_ocr.py` | Lectura con Claude de imágenes de tiquetes y fichas (opcional). |
| `ui_*.py`, `sesion.py`, `respaldo_externo.py`, `audit_ai.py` | Piezas compartidas de pantalla, sesión, respaldo y auditoría. |
| `migrar_v4_a_v5.py` | Migración de la base de la versión 4 (ver sección 4). |
| `tests/` | Pruebas automáticas. |

**Cómo agregar un módulo:** cree un archivo `mod_nombre.py` con una función `modulo_nombre(u)`, agregue una línea en el diccionario `MODULOS` de `app.py` con su nombre, su condición de acceso y su función, y (si debe poderse apagar) agréguelo en `DV.modulo_activo` y en `MODULOS_APAGABLES` de `mod_gerencia.py`.

## 3. Instalación local (para probar)

```bash
python3 -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # y complete los valores
streamlit run app.py
```

## 4. Actualizar desde la versión 4

1. Haga copia de la carpeta `data/` (o descargue el respaldo externo).
2. Ejecute `python3 migrar_v4_a_v5.py`. Muestra, tabla por tabla, cuántos registros había antes y después.
3. Si alguna tabla pierde registros, el script **se detiene y restaura la copia**. No continúe en ese caso.
4. El script es seguro de repetir: no borra ni renombra nada.

## 5. Publicar en Streamlit Community Cloud

- El repositorio de GitHub debe ser **privado**.
- En *Settings → Secrets* pegue el contenido de `.streamlit/secrets.toml.example` con sus valores reales.
- **Advertencia importante:** Streamlit Community Cloud **no tiene disco persistente**. Cuando la aplicación se reinicia, los datos guardados en la base pueden perderse. Por eso la versión 5 incluye el **respaldo externo cifrado** (S3, Cloudflare R2, Backblaze B2 o Wasabi). Configúrelo antes de usar la aplicación para trabajo real y guarde `BACKUP_CLAVE_CIFRADO` en un lugar seguro.
- Nunca suba secretos, contraseñas ni archivos de la carpeta `data/` al repositorio.

## 6. Reglas de permisos (resumen)

Niveles: Sin acceso · Ver · Editar · Director · Maestro. Gerencia asigna permisos por módulo y por persona. Las compras las aprueba la directora administrativa o quien Gerencia autorice a ver esa función. El buzón lo leen solo las personas que elija Gerencia (y Gerencia siempre).

## 7. Pruebas

```bash
pip install -r requirements-dev.txt
python3 -m pytest -q
```

Las pruebas usan una base temporal y no tocan los datos reales. Las pruebas que necesitan archivos reales de la empresa (manifiesto, nómina) solo corren si indica la carpeta con `MOON_GOLDEN_DIR`; esos archivos no van en el repositorio porque contienen datos de empleados.

## 8. Pendientes conocidos

- La lectura automática de tiquetes con Claude requiere `ANTHROPIC_API_KEY`. Sin clave, la aplicación funciona en modo manual asistido.
- Los formatos oficiales de los bancos para el pago de CxP deben confirmarse con los archivos reales de cada banco (las plantillas actuales son de prueba).

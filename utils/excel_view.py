
"""
Tablas con aspecto de hoja de Excel para Streamlit (basadas en AgGrid).

Incluye:
- Edición de celdas.
- Búsqueda rápida.
- Agregar y eliminar filas.
- Encabezados tipo Excel.
- Colores automáticos para la columna nr_1:
    I   = Rojo
    II  = Amarillo
    III = Verde

IMPORTANTE:
Solamente reconoce números romanos.
Los números normales no reciben color.
"""

import zlib
from typing import List, Optional

import pandas as pd
import streamlit as st
from st_aggrid import AgGrid, GridUpdateMode, DataReturnMode, JsCode

COL_ELIMINAR = "__eliminar__"


# ----------------------------------------------------------------------
# UTILIDADES
# ----------------------------------------------------------------------

def _letra_excel(n: int) -> str:
    """0 -> A, 1 -> B, ..., 25 -> Z, 26 -> AA ..."""

    letras = ""
    n += 1

    while n > 0:
        n, resto = divmod(n - 1, 26)
        letras = chr(65 + resto) + letras

    return letras


def _firma(df: pd.DataFrame) -> str:
    """Huella del DataFrame de origen."""

    try:
        h = int(
            pd.util.hash_pandas_object(
                df.astype(str),
                index=True
            ).sum()
        )
    except Exception:
        h = 0

    return f"{list(df.columns)}|{len(df)}|{h}"


def _preparar(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normaliza los valores del DataFrame para evitar
    incompatibilidades entre tipos de datos.
    """

    out = df.reset_index(drop=True).copy()

    for c in out.columns:

        if pd.api.types.is_datetime64_any_dtype(out[c]):
            out[c] = out[c].dt.strftime("%Y-%m-%d %H:%M")
            continue

        if out[c].dtype == object:

            valores = []

            for v in out[c]:

                if v is None:
                    valores.append(None)

                elif isinstance(v, bytes):
                    valores.append(
                        v.decode("utf-8", errors="replace")
                    )

                elif isinstance(v, (str, int, float, bool)):
                    valores.append(v)

                else:
                    valores.append(str(v))

            tipos = {
                type(v)
                for v in valores
                if v is not None
            }

            if len(tipos) > 1:
                valores = [
                    str(v) if v is not None else None
                    for v in valores
                ]

            out[c] = valores

    return out.astype(object).where(out.notna(), None)


def _es_texto_largo(serie: pd.Series) -> bool:

    try:
        return serie.dropna().astype(str).str.len().max() > 120

    except Exception:
        return False


def reiniciar_tabla_excel(key: str) -> None:
    """
    Descarta cambios sin guardar y vuelve a cargar
    la tabla desde el origen.
    """

    for sufijo in ("__df", "__firma"):
        st.session_state.pop(
            f"{key}{sufijo}",
            None
        )


# ----------------------------------------------------------------------
# ESTILOS EXCEL
# ----------------------------------------------------------------------

_CSS_EXCEL = {

    ".ag-root-wrapper": {
        "border": "1px solid #b7b7b7 !important",
        "border-radius": "0px !important",
        "font-family": "Calibri, 'Segoe UI', Arial, sans-serif !important",
    },

    # Fila de letras (A, B, C...)
    ".ag-header-group-cell": {
        "background-color": "#e6e6e6 !important",
        "color": "#444 !important",
        "font-weight": "600 !important",
        "border-right": "1px solid #b7b7b7 !important",
        "border-bottom": "1px solid #b7b7b7 !important",
    },

    ".ag-header-group-cell-label": {
        "justify-content": "center !important",
    },

    # Fila de nombres de columna
    ".ag-header": {
        "background-color": "#f3f3f3 !important",
        "border-bottom": "1px solid #b7b7b7 !important",
    },

    ".ag-header-cell": {
        "background-color": "#f3f3f3 !important",
        "color": "#222 !important",
        "font-weight": "600 !important",
        "font-size": "13px !important",
        "border-right": "1px solid #d0d0d0 !important",
    },

    # Celdas generales
    ".ag-row": {
        "background-color": "#ffffff !important",
        "border-bottom": "1px solid #d9d9d9 !important",
    },

    ".ag-row-odd": {
        "background-color": "#ffffff !important"
    },

    ".ag-row-hover": {
        "background-color": "#f5faf7 !important"
    },

    ".ag-cell": {
        "color": "#000 !important",
        "font-size": "13px !important",
        "border-right": "1px solid #d9d9d9 !important",
        "line-height": "26px !important",
        "padding-left": "6px !important",
        "padding-right": "6px !important",
    },

    # ----------------------------------------------------------
    # COLORES AUTOMÁTICOS DE RIESGOS
    # ----------------------------------------------------------

    # NIVEL I: ROJO
    ".ag-cell.riesgo-nivel-i": {
        "background-color": "#D32F2F !important",
        "color": "#FFFFFF !important",
        "font-weight": "bold !important",
        "text-align": "center !important",
    },

    # NIVEL II: AMARILLO
    ".ag-cell.riesgo-nivel-ii": {
        "background-color": "#FFC107 !important",
        "color": "#222222 !important",
        "font-weight": "bold !important",
        "text-align": "center !important",
    },

    # NIVEL III: VERDE
    ".ag-cell.riesgo-nivel-iii": {
        "background-color": "#2E7D32 !important",
        "color": "#FFFFFF !important",
        "font-weight": "bold !important",
        "text-align": "center !important",
    },

    ".ag-cell-focus, .ag-cell-focus:not(.ag-cell-range-selected)": {
        "border": "2px solid #217346 !important",
    },

    ".ag-cell-inline-editing": {
        "border": "2px solid #217346 !important",
        "box-shadow": "none !important",
    },

    # Columna de números de fila
    ".excel-rownum": {
        "background-color": "#f3f3f3 !important",
        "color": "#555 !important",
        "text-align": "center !important",
        "font-weight": "600 !important",
        "border-right": "1px solid #b7b7b7 !important",
        "justify-content": "center !important",
    },

    ".ag-body-horizontal-scroll, .ag-body-vertical-scroll": {
        "background-color": "#f3f3f3 !important",
    },
}


# ----------------------------------------------------------------------
# FUNCIONES JAVASCRIPT
# ----------------------------------------------------------------------

_JS_AUTOAJUSTAR = JsCode(
    """
    function(params) {

        var api = (
            params.columnApi &&
            params.columnApi.autoSizeColumns
        ) ? params.columnApi : params.api;

        var cols = api.getAllColumns
            ? api.getAllColumns()
            : api.getColumns();

        var ids = [];

        cols.forEach(function(c) {

            var id = c.getColId();

            if (
                id !== '__rownum__' &&
                id !== '__eliminar__'
            ) {
                ids.push(id);
            }
        });

        api.autoSizeColumns(ids, false);
    }
    """
)


_JS_NUM_FILA = JsCode(
    "function(p){ return p.node.rowIndex + 1; }"
)


_JS_NUM_FILA_CAMPO = JsCode(
    "function(p){ return (p.value === null || p.value === undefined "
    "|| p.value === '') ? '+' : p.value; }"
)


# ----------------------------------------------------------------------
# CLASIFICACIÓN DE NIVELES ROMANOS
# ----------------------------------------------------------------------
# IMPORTANTE:
# Solamente reconoce I, II y III.
# No reconoce 1, 2, 3 ni otros números normales.
# ----------------------------------------------------------------------

_JS_CLASE_NIVEL_I = JsCode(
    """
    function(p) {

        var valor = String(
            p.value == null ? '' : p.value
        ).trim().toUpperCase();

        return valor === 'I';
    }
    """
)


_JS_CLASE_NIVEL_II = JsCode(
    """
    function(p) {

        var valor = String(
            p.value == null ? '' : p.value
        ).trim().toUpperCase();

        return valor === 'II';
    }
    """
)


_JS_CLASE_NIVEL_III = JsCode(
    """
    function(p) {

        var valor = String(
            p.value == null ? '' : p.value
        ).trim().toUpperCase();

        return valor === 'III';
    }
    """
)


# ----------------------------------------------------------------------
# FUNCIÓN PRINCIPAL
# ----------------------------------------------------------------------

def tabla_excel(
    df: pd.DataFrame,
    key: str,
    editable: bool = True,
    height: int = 520,
    columnas_ocultas: Optional[List[str]] = None,
    columnas_no_editables: Optional[List[str]] = None,
    filtro_rapido: bool = True,
    permitir_filas: bool = False,
    columna_numero_fila: Optional[str] = None,
    letras_columna: bool = True,
    ancho_min_col: int = 110,
    ancho_max_col: int = 420,
) -> pd.DataFrame:

    """
    Muestra un DataFrame con aspecto de hoja de Excel.

    Permite editar, buscar, agregar y eliminar filas.

    Los colores automáticos se aplican únicamente
    a la columna nr_1 cuando contiene I, II o III.
    """

    columnas_ocultas = list(columnas_ocultas or [])
    columnas_no_editables = list(columnas_no_editables or [])

    original = df.reset_index(drop=True)

    es_numerica = {
        c: pd.api.types.is_numeric_dtype(original[c])
        for c in original.columns
    }

    k_df = f"{key}__df"
    k_firma = f"{key}__firma"
    k_ver = f"{key}__ver"

    # ----------------------------------------------------------
    # ESTADO DE LA TABLA
    # ----------------------------------------------------------

    firma = _firma(original)

    if (
        st.session_state.get(k_firma) != firma
        or k_df not in st.session_state
    ):

        base = _preparar(original)

        if permitir_filas:
            base[COL_ELIMINAR] = False

        st.session_state[k_df] = base
        st.session_state[k_firma] = firma

        st.session_state[k_ver] = (
            st.session_state.get(k_ver, 0) + 1
        )

    base = st.session_state[k_df]

    # ----------------------------------------------------------
    # BARRA DE HERRAMIENTAS
    # ----------------------------------------------------------

    texto_filtro = ""

    agregar = False
    borrar = False

    if permitir_filas and editable:

        c1, c2, c3 = st.columns([1.2, 1.6, 4])

        with c1:

            agregar = st.button(
                "➕ Agregar fila",
                key=f"{key}_btn_add",
                width="stretch"
            )

        with c2:

            borrar = st.button(
                "🗑️ Quitar marcadas",
                key=f"{key}_btn_del",
                width="stretch"
            )

        with c3:

            st.caption(
                "Marca la casilla 🗑 de las filas a quitar. "
                "Los cambios solo se aplican a la base de datos "
                "al pulsar Guardar."
            )

    if filtro_rapido:

        texto_filtro = st.text_input(
            "🔎 Buscar en la tabla",
            key=f"{key}_buscar",
            placeholder="Escribe para filtrar todas las columnas...",
        )

    # ----------------------------------------------------------
    # AGREGAR FILAS
    # ----------------------------------------------------------

    if agregar:

        fila = {
            c: None
            for c in base.columns
        }

        if COL_ELIMINAR in fila:
            fila[COL_ELIMINAR] = False

        base = pd.concat(
            [
                base,
                pd.DataFrame([fila], dtype=object)
            ],
            ignore_index=True
        )

        st.session_state[k_df] = base
        st.session_state[k_ver] += 1

    # ----------------------------------------------------------
    # ELIMINAR FILAS
    # ----------------------------------------------------------

    if borrar and COL_ELIMINAR in base.columns:

        marcadas = base[COL_ELIMINAR] == True  # noqa: E712

        base = base[
            ~marcadas
        ].reset_index(drop=True)

        base[COL_ELIMINAR] = False

        st.session_state[k_df] = base
        st.session_state[k_ver] += 1

    # ----------------------------------------------------------
    # DEFINICIÓN DE COLUMNAS
    # ----------------------------------------------------------

    if (
        columna_numero_fila
        and columna_numero_fila in base.columns
    ):

        col_num = {

            "headerName": "",

            "field": columna_numero_fila,

            "colId": "__rownum__",

            "valueFormatter": _JS_NUM_FILA_CAMPO,
        }

    else:

        columna_numero_fila = None

        col_num = {

            "headerName": "",

            "colId": "__rownum__",

            "valueGetter": _JS_NUM_FILA,
        }

    col_num.update({

        "width": 62,
        "minWidth": 62,
        "maxWidth": 90,

        "pinned": "left",

        "editable": False,

        "sortable": False,
        "filter": False,
        "resizable": False,

        "suppressMovable": True,
        "lockPosition": True,

        "cellClass": "excel-rownum",
    })

    column_defs = [col_num]

    # ----------------------------------------------------------
    # COLUMNA PARA ELIMINAR
    # ----------------------------------------------------------

    if permitir_filas and editable:

        column_defs.append({

            "headerName": "🗑",

            "field": COL_ELIMINAR,

            "colId": COL_ELIMINAR,

            "width": 52,
            "minWidth": 52,
            "maxWidth": 60,

            "pinned": "left",

            "editable": True,

            "sortable": False,
            "filter": False,
            "resizable": False,

            "suppressMovable": True,
            "lockPosition": True,

            "cellRenderer": "agCheckboxCellRenderer",
            "cellEditor": "agCheckboxCellEditor",

            "cellClass": "excel-rownum",
        })

    # ----------------------------------------------------------
    # COLUMNAS PRINCIPALES
    # ----------------------------------------------------------

    visibles = [

        c
        for c in base.columns

        if (
            c not in columnas_ocultas
            and c != COL_ELIMINAR
            and c != columna_numero_fila
        )
    ]

    for i, col in enumerate(visibles):

        numerica = es_numerica.get(col, False)

        hijo = {

            "headerName": str(col),

            "field": str(col),

            "editable": bool(
                editable
                and col not in columnas_no_editables
            ),

            "sortable": True,
            "filter": True,
            "resizable": True,

            "minWidth": ancho_min_col,
            "maxWidth": ancho_max_col,

            "tooltipField": str(col),
        }

        if numerica:

            hijo["type"] = "rightAligned"
            hijo["cellEditor"] = "agNumberCellEditor"

        elif _es_texto_largo(base[col]):

            hijo["cellEditor"] = "agLargeTextCellEditor"
            hijo["cellEditorPopup"] = True

        # ------------------------------------------------------
        # COLORES AUTOMÁTICOS EN nr_1
        # ------------------------------------------------------
        # Solo se colorean los valores romanos exactos:
        # I   = rojo
        # II  = amarillo
        # III = verde
        #
        # Los números 1, 2 y 3 quedan sin color.
        # También se aplica a los registros antiguos.
        # ------------------------------------------------------

        if str(col).strip().lower() == "nr_1":

            hijo["cellClassRules"] = {

                "riesgo-nivel-i":
                    _JS_CLASE_NIVEL_I,

                "riesgo-nivel-ii":
                    _JS_CLASE_NIVEL_II,

                "riesgo-nivel-iii":
                    _JS_CLASE_NIVEL_III,
            }

        # ------------------------------------------------------
        # ENCABEZADOS TIPO EXCEL
        # ------------------------------------------------------

        if letras_columna:

            column_defs.append({

                "headerName": _letra_excel(i),

                "marryChildren": True,

                "children": [hijo],
            })

        else:

            column_defs.append(hijo)

    # ----------------------------------------------------------
    # CONFIGURACIÓN AGGRID
    # ----------------------------------------------------------

    grid_options = {

        "columnDefs": column_defs,

        "defaultColDef": {

            "resizable": True,
            "sortable": True,
        },

        "rowHeight": 28,

        "headerHeight": 30,

        "groupHeaderHeight": 24,

        "suppressColumnVirtualisation": True,

        "enableCellTextSelection": True,

        "ensureDomOrder": True,

        "singleClickEdit": False,

        "stopEditingWhenCellsLoseFocus": True,

        "undoRedoCellEditing": True,

        "undoRedoCellEditingLimit": 50,

        "enterMovesDown": True,

        "enterMovesDownAfterEdit": True,

        "tooltipShowDelay": 400,

        "quickFilterText": texto_filtro,

        "onFirstDataRendered": _JS_AUTOAJUSTAR,
    }

    # ----------------------------------------------------------
    # CLAVE DE ACTUALIZACIÓN
    # ----------------------------------------------------------

    sufijo_filtro = (

        zlib.crc32(
            texto_filtro.encode("utf-8")
        )
        if texto_filtro
        else 0
    )

    clave_grid = (
        f"{key}_g"
        f"{st.session_state[k_ver]}_"
        f"{sufijo_filtro}"
    )

    # ----------------------------------------------------------
    # MOSTRAR TABLA
    # ----------------------------------------------------------

    respuesta = AgGrid(

        base,

        gridOptions=grid_options,

        height=height,

        theme="alpine",

        custom_css=_CSS_EXCEL,

        update_mode=GridUpdateMode.VALUE_CHANGED,

        data_return_mode=DataReturnMode.AS_INPUT,

        allow_unsafe_jscode=True,

        fit_columns_on_grid_load=False,

        reload_data=False,

        key=clave_grid,
    )

    # ----------------------------------------------------------
    # RECUPERAR CAMBIOS
    # ----------------------------------------------------------

    datos = (
        respuesta["data"]
        if respuesta is not None
        else None
    )

    if datos is not None:

        nuevo = pd.DataFrame(datos).reindex(
            columns=list(base.columns)
        )

        if len(nuevo) > 0 or len(base) == 0:

            st.session_state[k_df] = (
                nuevo.astype(object)
                .where(nuevo.notna(), None)
            )

            base = st.session_state[k_df]

    # ----------------------------------------------------------
    # RESULTADO FINAL
    # ----------------------------------------------------------

    resultado = base.drop(
        columns=[COL_ELIMINAR],
        errors="ignore"
    ).copy()

    resultado = resultado.reindex(
        columns=list(original.columns)
    )

    # Restaurar tipos numéricos cuando sea posible
    for c in resultado.columns:

        if es_numerica.get(c, False):

            resultado[c] = pd.to_numeric(
                resultado[c],
                errors="coerce"
            )

    return resultado

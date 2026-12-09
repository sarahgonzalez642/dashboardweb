import streamlit as st
import pandas as pd
from datetime import datetime

from database.normograma_db import (
    inicializar_tablas_normograma,
    cargar_matriz_legal,
    guardar_dataframe_normograma,
    insertar_norma,
    eliminar_norma,
    importar_excel_normograma,
    cargar_hallazgos_normativos,
    actualizar_estado_hallazgo,
    cargar_ultimas_ejecuciones,
)

from utils.exportadores_normograma import (
    generar_excel_normograma,
    generar_pdf_normograma,
)
from utils.excel_view import tabla_excel, reiniciar_tabla_excel


COLUMNAS_EDITABLES = [
    "numero",
    "norma",
    "fecha_expedicion",
    "estado_juridico",
    "autoridad_reguladora",
    "a_quienes_aplica",
    "descripcion",
    "descripcion_complementaria",
    "articulos_que_aplica",
    "plan_de_accion",
    "responsable",
    "cumple",
    "tipo_requisito",
    "justificacion",
    "fuente_primaria",
    "obligacion_verificable",
    "evidencia_objetiva",
    "estado_implementacion",
    "nivel",
    "riesgo",
    "id_requisito",
    "estado_juridico_detalle",
    "fuente_primaria_detalle",
    "obligacion_verificable_detalle",
    "evidencia_objetiva_detalle",
    "estado_implementacion_detalle",
    "criticidad",
    "plan_de_accion_detallado",
]


def _estilos():
    st.markdown(
        """
        <style>

        .norma-header {
            background: linear-gradient(145deg, #1E1E1E, #171717);
            border: 1px solid #333;
            border-radius: 16px;
            padding: 20px;
            margin-bottom: 20px;
        }

        .norma-card {
            background: linear-gradient(145deg, #1E1E1E, #171717);
            border: 1px solid #333;
            border-radius: 14px;
            padding: 18px;
            min-height: 110px;
        }

        .norma-card-number {
            color: #FFC107;
            font-size: 28px;
            font-weight: 800;
        }

        .norma-card-label {
            color: #9E9E9E;
            font-size: 13px;
        }

        </style>
        """,
        unsafe_allow_html=True
    )


def _valor(v):
    if v is None:
        return ""

    if pd.isna(v):
        return ""

    return str(v)


def render_normograma(
    volver_dashboard_callback,
    ir_agente_normativo_callback=None
):

    inicializar_tablas_normograma()
    _estilos()

    col_volver, col_agente, _ = st.columns([1.5, 1.8, 4])

    with col_volver:
        st.button(
            "⬅️ Dashboard",
            on_click=volver_dashboard_callback,
            key="btn_normograma_volver_dashboard",
            width="stretch"
        )

    with col_agente:
        if ir_agente_normativo_callback is not None:
            st.button(
                "🤖 Agente Normativo",
                on_click=ir_agente_normativo_callback,
                key="btn_normograma_ir_agente",
                width="stretch"
            )

    st.markdown(
        """
        <div class="norma-header">
            <h1 style="color:#FFC107;">
                ⚖️ Matriz Legal / Normograma
            </h1>
            <p style="color:#BDBDBD;">
                Gestión, seguimiento y actualización de requisitos legales
                de Ingeniería y Suministros J&M S.A.S.
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )

    df = cargar_matriz_legal()

    total = len(df)

    if not df.empty and "cumple" in df.columns:
        cumplen = int(
            df["cumple"]
            .fillna("")
            .astype(str)
            .str.lower()
            .isin(["si", "sí", "cumple"])
            .sum()
        )
    else:
        cumplen = 0

    pendientes = total - cumplen

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.markdown(
            f"""
            <div class="norma-card">
                <div class="norma-card-number">{total}</div>
                <div class="norma-card-label">Normas registradas</div>
            </div>
            """,
            unsafe_allow_html=True
        )

    with col2:
        st.markdown(
            f"""
            <div class="norma-card">
                <div class="norma-card-number">{cumplen}</div>
                <div class="norma-card-label">Cumplimientos</div>
            </div>
            """,
            unsafe_allow_html=True
        )

    with col3:
        st.markdown(
            f"""
            <div class="norma-card">
                <div class="norma-card-number">{pendientes}</div>
                <div class="norma-card-label">Pendientes / otros</div>
            </div>
            """,
            unsafe_allow_html=True
        )

    hallazgos = cargar_hallazgos_normativos()

    nuevos = 0

    if not hallazgos.empty and "estado" in hallazgos.columns:
        nuevos = int(
            (
                hallazgos["estado"]
                .astype(str)
                == "PENDIENTE_REVISION"
            ).sum()
        )

    with col4:
        st.markdown(
            f"""
            <div class="norma-card">
                <div class="norma-card-number">{nuevos}</div>
                <div class="norma-card-label">Hallazgos IA pendientes</div>
            </div>
            """,
            unsafe_allow_html=True
        )

    st.write("")

    pestañas = st.tabs(
        [
            "📋 Matriz Legal",
            "➕ Agregar",
            "🗑️ Eliminar",
            "📥 Importar Excel",
            "🤖 Hallazgos IA",
            "📤 Exportar"
        ]
    )

    # =========================================================
    # MATRIZ
    # =========================================================

    with pestañas[0]:

        col_busqueda, col_actualizar = st.columns([5, 1])

        with col_busqueda:
            busqueda = st.text_input(
                "🔎 Buscar norma, entidad, descripción, requisito o responsable"
            )

        with col_actualizar:
            st.write("")
            actualizar = st.button(
                "🔄 Actualizar",
                width="stretch"
            )

        if actualizar:
            st.cache_data.clear()
            st.rerun()

        df = cargar_matriz_legal(busqueda)

        if df.empty:
            st.warning(
                "No existen registros en la matriz legal."
            )
        else:

            st.info(
                "Puedes editar directamente las celdas. "
                "Para crear filas utiliza el botón de agregar. "
                "Después pulsa Guardar cambios."
            )

            columnas_mostrar = ["id"] + COLUMNAS_EDITABLES

            df_editor = df[
                [c for c in columnas_mostrar if c in df.columns]
            ].copy()

            df_editado = tabla_excel(
                df_editor,
                key="editor_normograma",
                editable=True,
                height=650,
                columnas_no_editables=["id"],
                filtro_rapido=False,   # ya tienes tu propio buscador arriba
                permitir_filas=False,  # las altas y bajas siguen en sus pestañas
            )

            if st.button(
                "💾 Guardar cambios",
                type="primary",
                width="stretch"
            ):

                try:
                    guardar_dataframe_normograma(
                        df_editado
                    )

                    reiniciar_tabla_excel("editor_normograma")

                    st.success(
                        "La matriz legal fue actualizada correctamente."
                    )

                    st.rerun()

                except Exception as e:
                    st.error(
                        f"Error actualizando la matriz: {e}"
                    )

    # =========================================================
    # AGREGAR
    # =========================================================

    with pestañas[1]:

        st.subheader(
            "➕ Agregar nuevo requisito legal"
        )

        with st.form("form_nueva_norma"):

            col1, col2 = st.columns(2)

            with col1:
                numero = st.text_input("Número")
                norma = st.text_input("Norma")
                fecha = st.text_input(
                    "Fecha de expedición"
                )
                estado = st.text_input(
                    "Estado jurídico",
                    value="VIGENTE"
                )
                autoridad = st.text_input(
                    "Autoridad reguladora"
                )
                aplica = st.text_area(
                    "¿A quiénes aplica?"
                )
                tipo = st.text_input(
                    "Tipo de requisito"
                )
                articulos = st.text_area(
                    "Artículos que aplica"
                )
                responsable = st.text_input(
                    "Responsable"
                )
                cumple = st.selectbox(
                    "Cumplimiento",
                    [
                        "Sí",
                        "No",
                        "Parcial",
                        "No aplica",
                        "Pendiente"
                    ]
                )

            with col2:

                descripcion = st.text_area(
                    "Descripción"
                )

                descripcion_complementaria = st.text_area(
                    "Descripción complementaria"
                )

                plan = st.text_area(
                    "Plan de acción"
                )

                justificacion = st.text_area(
                    "Justificación"
                )

                fuente = st.text_area(
                    "Fuente primaria"
                )

                obligacion = st.text_area(
                    "Obligación verificable"
                )

                evidencia = st.text_area(
                    "Evidencia objetiva"
                )

                estado_impl = st.text_input(
                    "Estado implementación"
                )

                nivel = st.text_input(
                    "Nivel (%)"
                )

                riesgo = st.text_input(
                    "Riesgo"
                )

                criticidad = st.text_input(
                    "Criticidad"
                )

            plan_detallado = st.text_area(
                "Plan de acción detallado"
            )

            guardar = st.form_submit_button(
                "💾 Agregar requisito legal",
                type="primary",
                width="stretch"
            )

            if guardar:

                datos = {
                    "numero": numero,
                    "norma": norma,
                    "fecha_expedicion": fecha,
                    "estado_juridico": estado,
                    "autoridad_reguladora": autoridad,
                    "a_quienes_aplica": aplica,
                    "descripcion": descripcion,
                    "descripcion_complementaria": descripcion_complementaria,
                    "articulos_que_aplica": articulos,
                    "plan_de_accion": plan,
                    "responsable": responsable,
                    "cumple": cumple,
                    "tipo_requisito": tipo,
                    "justificacion": justificacion,
                    "fuente_primaria": fuente,
                    "obligacion_verificable": obligacion,
                    "evidencia_objetiva": evidencia,
                    "estado_implementacion": estado_impl,
                    "nivel": nivel,
                    "riesgo": riesgo,
                    "id_requisito": "",
                    "estado_juridico_detalle": "",
                    "fuente_primaria_detalle": "",
                    "obligacion_verificable_detalle": "",
                    "evidencia_objetiva_detalle": "",
                    "estado_implementacion_detalle": "",
                    "criticidad": criticidad,
                    "plan_de_accion_detallado": plan_detallado
                }

                try:
                    insertar_norma(datos)

                    st.success(
                        "Requisito legal agregado correctamente."
                    )

                    st.rerun()

                except Exception as e:
                    st.error(
                        f"No fue posible agregar el requisito: {e}"
                    )

    # =========================================================
    # ELIMINAR
    # =========================================================

    with pestañas[2]:

        st.subheader(
            "🗑️ Eliminar requisito legal"
        )

        df_eliminar = cargar_matriz_legal()

        if df_eliminar.empty:
            st.info("No existen registros.")
        else:

            opciones = {}

            for _, fila in df_eliminar.iterrows():

                identificador = fila["id"]

                etiqueta = (
                    f"{identificador} | "
                    f"{_valor(fila.get('norma'))} | "
                    f"{_valor(fila.get('autoridad_reguladora'))}"
                )

                opciones[etiqueta] = identificador

            seleccionado = st.selectbox(
                "Seleccione el registro que desea eliminar",
                list(opciones.keys())
            )

            confirmar = st.checkbox(
                "Confirmo que deseo eliminar este registro"
            )

            if st.button(
                "🗑️ Eliminar registro",
                type="primary",
                disabled=not confirmar
            ):

                try:
                    eliminar_norma(
                        opciones[seleccionado]
                    )

                    st.success(
                        "Registro eliminado correctamente."
                    )

                    st.rerun()

                except Exception as e:
                    st.error(
                        f"Error eliminando registro: {e}"
                    )

    # =========================================================
    # IMPORTAR
    # =========================================================

    with pestañas[3]:

        st.subheader(
            "📥 Importar Excel al Normograma"
        )
        RUTA_EXCEL_PROYECTO = "datos/Excel_Unificado_Matrices_Legales_JM_2026.xlsx"

        st.info(
            "Carga directa del Excel del proyecto "
            "(hoja «Normograma y Seguimiento 2026», 452 registros)."
        )

        if st.button(
            "⚡ Cargar los 452 registros desde datos/ (reemplaza lo existente)",
            type="primary",
            key="btn_cargar_excel_proyecto"
        ):
            try:
                cantidad = importar_excel_normograma(
                    RUTA_EXCEL_PROYECTO,
                    reemplazar=True
                )
                st.success(f"Se importaron {cantidad} normas.")
                st.rerun()
            except Exception as e:
                st.error(f"Error importando Excel: {e}")

        st.markdown("---")

        archivo = st.file_uploader(
            "Seleccione el Excel del normograma",
            type=["xlsx"]
        )

        reemplazar = st.checkbox(
            "Reemplazar los registros existentes"
        )

        if archivo is not None:

            if st.button(
                "📥 Importar Excel",
                type="primary"
            ):

                ruta_temporal = (
                    "datos/"
                    + archivo.name
                )

                with open(
                    ruta_temporal,
                    "wb"
                ) as f:
                    f.write(
                        archivo.getbuffer()
                    )

                try:

                    cantidad = importar_excel_normograma(
                        ruta_temporal,
                        reemplazar=reemplazar
                    )

                    st.success(
                        f"Se importaron {cantidad} normas."
                    )

                    st.rerun()

                except Exception as e:
                    st.error(
                        f"Error importando Excel: {e}"
                    )

    # =========================================================
    # IA
    # =========================================================

    with pestañas[4]:

        st.subheader(
            "🤖 Agente IA de Vigilancia Normativa"
        )

        st.write(
            "El agente consulta fuentes oficiales, "
            "analiza posibles nuevas normas mediante Ollama "
            "y las registra para revisión humana."
        )

        if hallazgos.empty:

            st.info(
                "Todavía no hay hallazgos del agente."
            )

        else:

            for _, hallazgo in hallazgos.iterrows():

                with st.expander(
                    f"📌 {hallazgo.get('titulo', '')}"
                ):

                    st.write(
                        f"**Tipo:** {hallazgo.get('tipo_norma', '')}"
                    )

                    st.write(
                        f"**Entidad:** {hallazgo.get('entidad', '')}"
                    )

                    st.write(
                        f"**Fecha:** {hallazgo.get('fecha_norma', '')}"
                    )

                    st.write(
                        f"**Aplicabilidad:** "
                        f"{hallazgo.get('aplicabilidad', '')}"
                    )

                    st.write(
                        f"**Nivel:** "
                        f"{hallazgo.get('nivel_aplicabilidad', '')}"
                    )

                    st.write(
                        f"**Obligaciones:** "
                        f"{hallazgo.get('obligaciones', '')}"
                    )

                    st.write(
                        f"**Acciones sugeridas:** "
                        f"{hallazgo.get('acciones_sugeridas', '')}"
                    )

                    st.markdown(
                        f"[🌐 Consultar fuente oficial]({hallazgo.get('fuente_url')})"
                    )

                    estado_actual = hallazgo.get(
                        "estado",
                        "PENDIENTE_REVISION"
                    )

                    nuevo_estado = st.selectbox(
                        "Estado",
                        [
                            "PENDIENTE_REVISION",
                            "APLICA",
                            "NO_APLICA",
                            "EN_ANALISIS"
                        ],
                        index=[
                            "PENDIENTE_REVISION",
                            "APLICA",
                            "NO_APLICA",
                            "EN_ANALISIS"
                        ].index(estado_actual)
                        if estado_actual in [
                            "PENDIENTE_REVISION",
                            "APLICA",
                            "NO_APLICA",
                            "EN_ANALISIS"
                        ]
                        else 0,
                        key=f"estado_{hallazgo['id']}"
                    )

                    observaciones = st.text_area(
                        "Observaciones",
                        value=_valor(
                            hallazgo.get(
                                "observaciones"
                            )
                        ),
                        key=f"obs_{hallazgo['id']}"
                    )

                    if st.button(
                        "💾 Actualizar revisión",
                        key=f"guardar_hallazgo_{hallazgo['id']}"
                    ):

                        actualizar_estado_hallazgo(
                            hallazgo["id"],
                            nuevo_estado,
                            st.session_state
                            .get("usuario_actual", {})
                            .get("nombre"),
                            observaciones
                        )

                        st.success(
                            "Revisión actualizada."
                        )

                        st.rerun()

    # =========================================================
    # EXPORTAR
    # =========================================================

    with pestañas[5]:

        st.subheader(
            "📤 Exportar Normograma"
        )

        df_exportar = cargar_matriz_legal()

        if df_exportar.empty:

            st.info(
                "No existen datos para exportar."
            )

        else:

            marca = datetime.now().strftime(
                "%Y%m%d_%H%M"
            )

            col_pdf, col_excel = st.columns(2)

            with col_excel:

                excel_bytes = generar_excel_normograma(
                    df_exportar
                )

                st.download_button(
                    "📊 Descargar Excel",
                    data=excel_bytes,
                    file_name=f"normograma_{marca}.xlsx",
                    mime=(
                        "application/vnd.openxmlformats-officedocument."
                        "spreadsheetml.sheet"
                    ),
                    width="stretch"
                )

            with col_pdf:

                pdf_bytes = generar_pdf_normograma(
                    df_exportar
                )

                st.download_button(
                    "📄 Descargar PDF",
                    data=pdf_bytes,
                    file_name=f"normograma_{marca}.pdf",
                    mime="application/pdf",
                    width="stretch"
                )

        st.markdown("---")

        st.subheader(
            "🤖 Historial de ejecuciones del agente"
        )

        ejecuciones = cargar_ultimas_ejecuciones()

        if not ejecuciones.empty:
            st.dataframe(
                ejecuciones,
                width="stretch"
            )
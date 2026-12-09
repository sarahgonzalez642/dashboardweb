
import json
import hashlib

import pandas as pd
import streamlit as st

from datetime import datetime

from utils.analizador_documentos import (
    analizar_documento,
    resultado_json
)

from utils.permisos import (
    puede_editar_modulo
)


# ============================================================
# CONFIGURACIÓN
# ============================================================

TIPOS_ANALISIS = [

    "Análisis integral",

    "Cumplimiento legal",

    "Seguridad y Salud en el Trabajo",

    "Calidad",

    "Gestión ambiental",

    "Procedimientos e instructivos",

    "Auditoría documental",

    "Identificación de riesgos",

    "Comparación contra requisitos"

]


# ============================================================
# ESTILOS
# ============================================================

def _estilos():

    st.markdown("""
    <style>

        .analizador-card {
            background: #1c1c1c;
            border: 1px solid #383838;
            border-radius: 12px;
            padding: 18px;
            margin-bottom: 12px;
        }

        .analizador-titulo {
            color: #FFC107;
            font-size: 17px;
            font-weight: bold;
        }

        .analizador-subtitulo {
            color: #AAAAAA;
            font-size: 13px;
        }

    </style>
    """, unsafe_allow_html=True)


# ============================================================
# INDICADOR DE RIESGO
# ============================================================

def _color_riesgo(nivel):

    colores = {

        "Crítico": "🔴",

        "Alto": "🟠",

        "Medio": "🟡",

        "Bajo": "🟢",

        "No determinado": "⚪"

    }

    return colores.get(
        nivel,
        "⚪"
    )


# ============================================================
# MOSTRAR RESULTADOS
# ============================================================

def _mostrar_resultados(resultado):

    st.subheader("📄 Información general")

    a, b, c = st.columns(3)

    a.metric(
        "Tipo de documento",
        resultado.get(
            "tipo_documento",
            "No determinado"
        )
    )

    b.metric(
        "Bloques analizados",
        resultado.get(
            "bloques_analizados",
            0
        )
    )

    c.metric(
        "Caracteres analizados",
        resultado.get(
            "caracteres_analizados",
            0
        )
    )

    with st.container(border=True):

        st.markdown("**Resumen del documento**")

        st.write(
            resultado.get(
                "resumen",
                "Sin resumen."
            )
        )

        st.markdown("**Objetivo identificado**")

        st.write(
            resultado.get(
                "objetivo",
                "No identificado."
            )
        )

    # ========================================================
    # INDICADORES
    # ========================================================

    hallazgos = resultado.get(
        "incumplimientos",
        []
    )

    comparaciones = resultado.get(
        "comparacion_requisitos",
        []
    )

    mejoras = resultado.get(
        "mejoras",
        []
    )

    h_criticos = sum(
        1 for h in hallazgos
        if h.get("nivel_riesgo") == "Crítico"
    )

    h_altos = sum(
        1 for h in hallazgos
        if h.get("nivel_riesgo") == "Alto"
    )

    h_medios = sum(
        1 for h in hallazgos
        if h.get("nivel_riesgo") == "Medio"
    )

    h_bajos = sum(
        1 for h in hallazgos
        if h.get("nivel_riesgo") == "Bajo"
    )

    st.subheader("📊 Resultados del análisis")

    c1, c2, c3, c4, c5 = st.columns(5)

    c1.metric(
        "Hallazgos",
        len(hallazgos)
    )

    c2.metric(
        "Críticos",
        h_criticos
    )

    c3.metric(
        "Altos",
        h_altos
    )

    c4.metric(
        "Medios",
        h_medios
    )

    c5.metric(
        "Mejoras",
        len(mejoras)
    )

    # ========================================================
    # HALLAZGOS
    # ========================================================

    st.divider()

    st.subheader("🚩 Incumplimientos y hallazgos")

    if hallazgos:

        for numero, hallazgo in enumerate(
            hallazgos,
            start=1
        ):

            riesgo = hallazgo.get(
                "nivel_riesgo",
                "No determinado"
            )

            clasificacion = hallazgo.get(
                "clasificacion",
                "No determinada"
            )

            with st.expander(

                f"{_color_riesgo(riesgo)} "
                f"Hallazgo {numero} | "
                f"{clasificacion} | "
                f"Riesgo: {riesgo}",

                expanded=True

            ):

                st.markdown("**Requisito evaluado**")

                st.write(
                    hallazgo.get(
                        "requisito",
                        "No especificado."
                    )
                )

                st.markdown("**Descripción del hallazgo**")

                st.write(
                    hallazgo.get(
                        "hallazgo",
                        "Sin descripción."
                    )
                )

                st.markdown("**Evidencia documental**")

                st.info(
                    hallazgo.get(
                        "evidencia",
                        "No se identificó evidencia específica."
                    )
                )

                st.markdown("**Justificación técnica**")

                st.write(
                    hallazgo.get(
                        "justificacion",
                        "Sin justificación."
                    )
                )

                st.markdown("**Recomendación de mejora**")

                st.success(
                    hallazgo.get(
                        "recomendacion",
                        "Requiere revisión humana."
                    )
                )

    else:

        st.success(
            "La IA no identificó hallazgos en el contenido "
            "analizado. Esto no constituye certificación "
            "de cumplimiento."
        )

    # ========================================================
    # COMPARACIÓN DE REQUISITOS
    # ========================================================

    st.divider()

    st.subheader("⚖️ Comparación de requisitos")

    if comparaciones:

        df_comparacion = pd.DataFrame([

            {

                "Requisito": x.get(
                    "requisito",
                    ""
                ),

                "Resultado": x.get(
                    "resultado",
                    ""
                ),

                "Evidencia": x.get(
                    "evidencia",
                    ""
                ),

                "Observación": x.get(
                    "observacion",
                    ""
                )

            }

            for x in comparaciones

        ])

        st.dataframe(
            df_comparacion,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "No se generaron comparaciones específicas. "
            "Ingresa requisitos de referencia para realizar "
            "una comparación documental."
        )

    # ========================================================
    # DATOS EXTRAÍDOS
    # ========================================================

    st.divider()

    with st.expander(
        "📌 Información extraída del documento"
    ):

        datos = resultado.get(
            "datos_extraidos",
            []
        )

        if datos:

            st.dataframe(

                pd.DataFrame(datos),

                use_container_width=True,

                hide_index=True

            )

        else:

            st.info(
                "No se extrajeron datos estructurados."
            )

    # ========================================================
    # OBSERVACIONES
    # ========================================================

    st.subheader("📝 Observaciones")

    observaciones = resultado.get(
        "observaciones",
        []
    )

    if observaciones:

        for observacion in observaciones:

            st.markdown(
                f"- {observacion}"
            )

    else:

        st.caption(
            "No se generaron observaciones adicionales."
        )

    # ========================================================
    # MEJORAS
    # ========================================================

    st.subheader("💡 Recomendaciones de mejora")

    if mejoras:

        for mejora in mejoras:

            st.success(
                mejora
            )

    else:

        st.caption(
            "No se generaron recomendaciones adicionales."
        )

    # ========================================================
    # LIMITACIONES
    # ========================================================

    limitaciones = resultado.get(
        "limitaciones",
        []
    )

    if limitaciones:

        st.warning(
            "Limitaciones del análisis"
        )

        for limitacion in limitaciones:

            st.write(
                f"- {limitacion}"
            )


# ============================================================
# VISTA PRINCIPAL
# ============================================================

def render_analizador_documentos(
    cambiar_a_dashboard=None
):

    _estilos()

    st.title(
        "🤖 Analizador de documentos con IA"
    )

    st.caption(
        "Análisis inteligente de documentos empresariales, "
        "identificación de incumplimientos y evaluación "
        "de requisitos."
    )

    # ========================================================
    # PERMISOS
    # ========================================================

    puede_editar = puede_editar_modulo(
        "analizador_documentos"
    )

    if not puede_editar:

        st.info(
            "Tu usuario tiene acceso de consulta. "
            "Solicita permisos de edición para realizar "
            "nuevos análisis."
        )

    # ========================================================
    # DESCRIPCIÓN
    # ========================================================

    with st.container(border=True):

        st.markdown(
            "### 📚 ¿Qué puede hacer este módulo?"
        )

        st.write(
            "El analizador utiliza inteligencia artificial "
            "para leer documentos empresariales, identificar "
            "desviaciones, comparar requisitos y proponer "
            "acciones de mejora."
        )

        st.caption(
            "Los documentos se procesan en memoria durante "
            "el análisis. Esta versión no almacena los archivos "
            "en PostgreSQL."
        )

    # ========================================================
    # PESTAÑAS
    # ========================================================

    tab_analizar, tab_resultados = st.tabs([

        "📤 Analizar documentos",

        "📊 Resultados de análisis"

    ])

    # ========================================================
    # PESTAÑA 1: ANALIZAR
    # ========================================================

    with tab_analizar:

        st.subheader(
            "Cargar documentos"
        )

        archivos = st.file_uploader(

            "Selecciona los documentos que deseas analizar",

            type=[
                "pdf",
                "docx",
                "xlsx",
                "xlsm"
            ],

            accept_multiple_files=True,

            help=(
                "Formatos admitidos: PDF, Word DOCX, "
                "Excel XLSX y XLSM. Máximo 20 MB por documento."
            ),

            disabled=not puede_editar

        )

        if archivos:

            st.success(
                f"{len(archivos)} documento(s) seleccionado(s)."
            )

            for archivo in archivos:

                st.write(
                    f"📄 {archivo.name} "
                    f"({archivo.size / 1024:.1f} KB)"
                )

        st.divider()

        st.subheader(
            "Configuración del análisis"
        )

        tipo_analisis = st.selectbox(

            "Tipo de análisis",

            TIPOS_ANALISIS,

            disabled=not puede_editar

        )

        requisitos = st.text_area(

            "Requisitos legales, técnicos o internos de referencia",

            height=180,

            placeholder=(
                "Ejemplo:\n"
                "- Decreto 1072 de 2015, requisitos aplicables.\n"
                "- Resolución 0312 de 2019, estándares mínimos.\n"
                "- Procedimiento interno de inspecciones.\n"
                "- Política de seguridad y salud en el trabajo.\n\n"
                "Escribe aquí los requisitos concretos que "
                "quieres comparar contra el documento."
            ),

            help=(
                "Puedes pegar requisitos legales, apartados "
                "de normas, procedimientos internos o criterios "
                "de auditoría."
            ),

            disabled=not puede_editar

        )

        st.caption(
            "Para obtener comparaciones precisas, proporciona "
            "el texto de los requisitos que deseas evaluar."
        )

        st.divider()

        ejecutar = st.button(

            "🚀 Ejecutar análisis con inteligencia artificial",

            type="primary",

            use_container_width=True,

            disabled=(
                not puede_editar
                or not archivos
            )

        )

        if ejecutar:

            resultados_nuevos = {}

            barra = st.progress(0)

            estado = st.empty()

            errores = []

            total = len(archivos)

            for indice, archivo in enumerate(
                archivos,
                start=1
            ):

                estado.info(
                    f"Analizando {archivo.name} "
                    f"({indice} de {total})..."
                )

                try:

                    contenido = archivo.getvalue()

                    resultado = analizar_documento(

                        archivo.name,

                        contenido,

                        requisitos,

                        tipo_analisis

                    )

                    resultado["fecha_analisis"] = (
                        datetime.now().strftime(
                            "%Y-%m-%d %H:%M:%S"
                        )
                    )

                    resultado["tipo_analisis"] = (
                        tipo_analisis
                    )

                    resultado["requisitos_referencia"] = (
                        requisitos
                    )

                    identificador = hashlib.sha256(
                        (
                            archivo.name
                            + str(archivo.size)
                            + str(datetime.now().timestamp())
                        ).encode("utf-8")
                    ).hexdigest()[:16]

                    resultados_nuevos[
                        identificador
                    ] = resultado

                    st.success(
                        f"Análisis terminado: {archivo.name}"
                    )

                except Exception as error:

                    errores.append({

                        "archivo": archivo.name,

                        "error": str(error)

                    })

                    st.error(
                        f"Error analizando {archivo.name}: {error}"
                    )

                barra.progress(
                    indice / total
                )

            estado.empty()

            if resultados_nuevos:

                historial = st.session_state.get(
                    "historial_analizador",
                    {}
                )

                historial.update(
                    resultados_nuevos
                )

                st.session_state[
                    "historial_analizador"
                ] = historial

                st.session_state[
                    "ultimo_analisis_ia"
                ] = list(
                    resultados_nuevos.keys()
                )

                st.success(
                    f"Se completaron {len(resultados_nuevos)} "
                    "análisis correctamente."
                )

            if errores:

                st.warning(
                    f"{len(errores)} documento(s) no pudieron "
                    "ser analizados."
                )

                st.session_state[
                    "errores_analizador"
                ] = errores

    # ========================================================
    # PESTAÑA 2: RESULTADOS
    # ========================================================

    with tab_resultados:

        historial = st.session_state.get(
            "historial_analizador",
            {}
        )

        if not historial:

            st.info(
                "Todavía no existen análisis en esta sesión. "
                "Carga documentos y ejecuta el análisis."
            )

        else:

            st.subheader(
                "Historial de análisis"
            )

            opciones = {

                (
                    resultado["nombre_documento"]
                    + " | "
                    + resultado.get(
                        "fecha_analisis",
                        ""
                    )
                ): identificador

                for identificador, resultado in historial.items()

            }

            seleccionado = st.selectbox(

                "Selecciona un análisis",

                list(opciones.keys())

            )

            resultado = historial[
                opciones[seleccionado]
            ]

            _mostrar_resultados(
                resultado
            )

            st.divider()

            st.subheader(
                "Exportar resultado"
            )

            st.download_button(

                "⬇️ Descargar análisis JSON",

                data=resultado_json(
                    resultado
                ).encode("utf-8"),

                file_name=(
                    "analisis_"
                    + resultado["nombre_documento"]
                    .rsplit(".", 1)[0]
                    + ".json"
                ),

                mime="application/json",

                use_container_width=True

            )

            if puede_editar:

                if st.button(
                    "🗑️ Eliminar análisis de esta sesión"
                ):

                    del historial[
                        opciones[seleccionado]
                    ]

                    st.session_state[
                        "historial_analizador"
                    ] = historial

                    st.rerun()


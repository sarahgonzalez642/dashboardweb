import calendar
from datetime import date, datetime, timedelta

import streamlit as st
import pandas as pd

from agente_legal.agent import ejecutar_vigilancia
from agente_legal.busqueda_normativa import (
    buscar_norma,
    extraer_previsualizacion,
)
from agente_legal.config import (
    OLLAMA_URL,
    OLLAMA_MODEL,
    DIAS_REVISION,
    MAX_ENLACES_POR_FUENTE,
)

from agente_legal.fuentes_oficiales import (
    ENTIDADES_PUBLICAS,
    fuentes_por_entidades,
    tiene_fuente,
)

from database.normograma_db import (
    inicializar_tablas_normograma,
    cargar_hallazgos_normativos,
    cargar_ultimas_ejecuciones,
)


MESES_ES = [
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
]

MODO_DIAS = "📆 Últimos días"
MODO_MESES = "🗓️ Por meses (de mes a mes)"
MODO_ANIOS = "📅 Por años (de año a año)"
MODO_FECHAS = "🎯 Rango de fechas exacto"

ANIO_MINIMO = 1990


def _estilos():
    st.markdown(
        """
        <style>

        .agente-header {
            background:
                linear-gradient(
                    135deg,
                    #1b1b1b 0%,
                    #242424 55%,
                    #151515 100%
                );

            border: 1px solid #3a3a3a;
            border-radius: 18px;
            padding: 28px;
            margin-bottom: 22px;

            box-shadow:
                0 10px 30px rgba(0,0,0,0.35);
        }

        .agente-header h1 {
            color: #FFC107;
            margin-bottom: 5px;
        }

        .agente-header p {
            color: #BDBDBD;
            margin: 0;
        }

        .agente-card {
            background:
                linear-gradient(
                    145deg,
                    #1E1E1E,
                    #171717
                );

            border: 1px solid #333333;
            border-radius: 15px;
            padding: 20px;
            min-height: 125px;

            box-shadow:
                0 8px 24px rgba(0,0,0,0.25);
        }

        .agente-card-number {
            color: #FFC107;
            font-size: 30px;
            font-weight: 800;
        }

        .agente-card-label {
            color: #9E9E9E;
            font-size: 13px;
        }

        .agente-status {
            border-radius: 12px;
            padding: 14px 18px;
            margin: 10px 0;
        }

        .agente-ok {
            background: rgba(76,175,80,0.12);
            border: 1px solid rgba(76,175,80,0.45);
        }

        .agente-warning {
            background: rgba(255,193,7,0.12);
            border: 1px solid rgba(255,193,7,0.45);
        }

        .agente-error {
            background: rgba(244,67,54,0.12);
            border: 1px solid rgba(244,67,54,0.45);
        }

        .agente-rango {
            background: rgba(255,193,7,0.10);
            border: 1px solid rgba(255,193,7,0.40);
            border-radius: 12px;
            padding: 12px 18px;
            margin: 8px 0 14px 0;
            color: #E0E0E0;
        }

        </style>
        """,
        unsafe_allow_html=True
    )


def _valor(valor):
    if valor is None:
        return ""

    try:
        if pd.isna(valor):
            return ""
    except Exception:
        pass

    return str(valor)


def _fmt(fecha):
    return fecha.strftime("%d/%m/%Y")


def _tarjeta(icono, etiqueta, valor):
    st.markdown(
        f"""
        <div class="agente-card">
            <div class="agente-card-number">{icono}</div>
            <div class="agente-card-label">{etiqueta}</div>
            <div style="color:#E0E0E0; margin-top:8px;">{valor}</div>
        </div>
        """,
        unsafe_allow_html=True
    )


# ==========================================================
# SELECTOR DE ENTIDADES PÚBLICAS
# ==========================================================

def _etiqueta_entidad(entidad):
    return entidad if tiene_fuente(entidad) else f"{entidad}  (sin fuente configurada)"


def _selector_entidades():
    """
    Muestra el filtro de entidades públicas.
    Devuelve (entidades, resumen, error).

    - entidades = []  -> el agente consulta todas las fuentes configuradas.
    - entidades = [...] -> solo consulta las entidades elegidas.
    """

    todas = st.checkbox(
        "Consultar todas las entidades",
        value=True,
        key="agente_todas_entidades",
        help="Desmárcala para elegir una o varias entidades específicas."
    )

    if todas:

        fuentes, _ = fuentes_por_entidades(None)

        return (
            [],
            f"Todas las entidades ({len(fuentes)} páginas de consulta)",
            None
        )

    elegidas = st.multiselect(
        "Entidades públicas a consultar",
        options=ENTIDADES_PUBLICAS,
        default=[],
        format_func=_etiqueta_entidad,
        placeholder="Escribe para buscar y elige una o varias entidades",
        key="agente_entidades"
    )

    if not elegidas:
        return (
            [],
            "",
            "Elige al menos una entidad o marca "
            "\"Consultar todas las entidades\"."
        )

    fuentes, sin_fuente = fuentes_por_entidades(elegidas)

    if not fuentes:
        return (
            elegidas,
            "",
            "Ninguna de las entidades elegidas tiene página de consulta "
            "configurada. Agrega su URL en "
            "agente_legal/fuentes_oficiales.py o elige otras."
        )

    if sin_fuente:
        st.warning(
            "Estas entidades no tienen página de consulta configurada y "
            "se omitirán: " + "; ".join(sin_fuente)
        )

    return (
        elegidas,
        f"{len(elegidas)} entidad(es) · {len(fuentes)} página(s) de consulta",
        None
    )


# ==========================================================
# SELECTOR DE RANGO DE FECHAS
# ==========================================================

def _selector_rango():
    """
    Muestra los controles del filtro de fechas.
    Devuelve (fecha_desde, fecha_hasta, descripcion, error).
    Si hay error, fecha_desde y fecha_hasta son None.
    """

    hoy = datetime.now().date()
    anio_actual = hoy.year

    anios = list(range(anio_actual, ANIO_MINIMO - 1, -1))

    modo = st.radio(
        "¿Cómo quieres definir el periodo de consulta?",
        [MODO_DIAS, MODO_MESES, MODO_ANIOS, MODO_FECHAS],
        horizontal=True,
        key="agente_modo_rango"
    )

    desde = None
    hasta = None
    descripcion = ""
    error = None

    # ------------------------------------------------------
    # ÚLTIMOS DÍAS
    # ------------------------------------------------------
    if modo == MODO_DIAS:

        dias = st.number_input(
            "Últimos N días",
            min_value=1,
            max_value=3650,
            value=int(DIAS_REVISION),
            step=1,
            key="agente_dias"
        )

        desde = hoy - timedelta(days=int(dias))
        hasta = hoy
        descripcion = f"Últimos {int(dias)} días"

    # ------------------------------------------------------
    # POR MESES
    # ------------------------------------------------------
    elif modo == MODO_MESES:

        st.caption(
            "Elige el mes inicial y el mes final. "
            "Se incluyen ambos meses completos. "
            "Para consultar un solo mes, deja el mismo mes en los dos lados."
        )

        m1, m2, m3, m4 = st.columns(4)

        with m1:
            anio_d = st.selectbox(
                "Año inicial",
                anios,
                index=0,
                key="agente_mes_anio_desde"
            )

        with m2:
            mes_d = st.selectbox(
                "Mes inicial",
                list(range(1, 13)),
                index=max(hoy.month - 1, 0),
                format_func=lambda m: MESES_ES[m - 1],
                key="agente_mes_desde"
            )

        with m3:
            anio_h = st.selectbox(
                "Año final",
                anios,
                index=0,
                key="agente_mes_anio_hasta"
            )

        with m4:
            mes_h = st.selectbox(
                "Mes final",
                list(range(1, 13)),
                index=max(hoy.month - 1, 0),
                format_func=lambda m: MESES_ES[m - 1],
                key="agente_mes_hasta"
            )

        desde = date(anio_d, mes_d, 1)
        hasta = date(
            anio_h,
            mes_h,
            calendar.monthrange(anio_h, mes_h)[1]
        )

        descripcion = (
            f"De {MESES_ES[mes_d - 1]} {anio_d} "
            f"a {MESES_ES[mes_h - 1]} {anio_h}"
        )

    # ------------------------------------------------------
    # POR AÑOS
    # ------------------------------------------------------
    elif modo == MODO_ANIOS:

        st.caption(
            "Elige el año inicial y el año final. "
            "Se incluyen ambos años completos. "
            "Para consultar un solo año, deja el mismo año en los dos lados."
        )

        a1, a2 = st.columns(2)

        with a1:
            anio_d = st.selectbox(
                "Año inicial",
                anios,
                index=0,
                key="agente_anio_desde"
            )

        with a2:
            anio_h = st.selectbox(
                "Año final",
                anios,
                index=0,
                key="agente_anio_hasta"
            )

        desde = date(anio_d, 1, 1)
        hasta = date(anio_h, 12, 31)

        descripcion = (
            f"Año {anio_d}"
            if anio_d == anio_h
            else f"De {anio_d} a {anio_h}"
        )

    # ------------------------------------------------------
    # RANGO EXACTO
    # ------------------------------------------------------
    else:

        st.caption(
            "Selecciona la fecha inicial y la fecha final en el calendario."
        )

        f1, f2 = st.columns(2)

        with f1:
            desde = st.date_input(
                "Fecha inicial",
                value=hoy - timedelta(days=int(DIAS_REVISION)),
                min_value=date(ANIO_MINIMO, 1, 1),
                max_value=hoy,
                format="DD/MM/YYYY",
                key="agente_fecha_desde"
            )

        with f2:
            hasta = st.date_input(
                "Fecha final",
                value=hoy,
                min_value=date(ANIO_MINIMO, 1, 1),
                max_value=hoy,
                format="DD/MM/YYYY",
                key="agente_fecha_hasta"
            )

        descripcion = "Rango exacto"

    # ------------------------------------------------------
    # VALIDACIONES
    # ------------------------------------------------------
    if desde > hasta:
        error = (
            "La fecha inicial no puede ser posterior a la fecha final. "
            "Corrige el rango para poder ejecutar el agente."
        )
        return None, None, descripcion, error

    if hasta > hoy:
        hasta = hoy

    return desde, hasta, descripcion, None


def render_agente_normativo(
    volver_dashboard_callback,
    volver_normograma_callback
):

    inicializar_tablas_normograma()
    _estilos()

    # ==========================================================
    # BOTONES SUPERIORES
    # ==========================================================

    col1, col2, col3 = st.columns([1.5, 1.5, 4])

    with col1:
        if st.button(
            "⬅️ Dashboard",
            width="stretch"
        ):
            volver_dashboard_callback()
            st.rerun()

    with col2:
        if st.button(
            "⚖️ Matriz Legal",
            width="stretch"
        ):
            volver_normograma_callback()
            st.rerun()

    # ==========================================================
    # ENCABEZADO
    # ==========================================================

    st.markdown(
        """
        <div class="agente-header">
            <h1>
                🤖 Agente de Vigilancia Normativa
            </h1>
            <p>
                Automatiza la búsqueda y análisis de nuevas
                normas, decretos, resoluciones y demás requisitos
                legales relacionados con la organización.
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )

    
    # ==========================================================
    # BÚSQUEDA MANUAL DE NORMAS POR NOMBRE O NÚMERO
    # ==========================================================

    st.markdown("---")
    st.subheader("🔎 Buscar una norma específica")

    st.write(
        "Consulta leyes, decretos, resoluciones y circulares "
        "por su número, año o nombre. Se priorizan las fuentes "
        "oficiales colombianas."
    )

    with st.form("form_busqueda_norma_especifica"):

        consulta_norma = st.text_input(
            "Nombre o número de la norma",
            placeholder=(
                "Ej.: Resolución 0312 de 2019"
            ),
            help=(
                "Puedes escribir el número, el año o el nombre "
                "de la disposición que necesitas consultar."
            ),
        )

        col_tipo, col_limite = st.columns(2)

        with col_tipo:
            tipo_norma_busqueda = st.selectbox(
                "Tipo de disposición",
                [
                    "Todas",
                    "Ley",
                    "Decreto",
                    "Resolución",
                    "Circular",
                    "Otro",
                ],
            )

        with col_limite:
            limite_normas = st.selectbox(
                "Máximo de resultados",
                [5, 8, 12],
                index=1,
            )

        buscar_norma_btn = st.form_submit_button(
            "🔍 BUSCAR NORMA",
            type="primary",
            width="stretch",
        )

    if buscar_norma_btn:

        if not consulta_norma.strip():

            st.warning(
                "Escribe el nombre o número de la norma."
            )

        else:

            try:
                with st.spinner(
                    "Consultando buscadores y fuentes disponibles..."
                ):
                    resultado_busqueda = buscar_norma(
                        consulta=consulta_norma,
                        tipo=tipo_norma_busqueda,
                        limite=limite_normas,
                    )

                st.session_state[
                    "resultado_busqueda_norma"
                ] = resultado_busqueda

                st.session_state[
                    "consulta_busqueda_norma"
                ] = consulta_norma

            except Exception as error:

                st.error(
                    f"No fue posible realizar la búsqueda: {error}"
                )

    resultado_busqueda = st.session_state.get(
        "resultado_busqueda_norma"
    )

    if resultado_busqueda:

        st.markdown("### 📚 Resultados encontrados")

        st.caption(
            "Consulta: "
            + st.session_state.get(
                "consulta_busqueda_norma", ""
            )
        )

        resultados = resultado_busqueda.get(
            "resultados", []
        )

        errores_busqueda = resultado_busqueda.get(
            "errores", []
        )

        if errores_busqueda:
            for error_busqueda in errores_busqueda:
                st.warning(error_busqueda)

        if not resultados:

            st.warning(
                "No se encontraron resultados disponibles. "
                "Intenta con el nombre exacto, el número y el año, "
                "o consulta directamente un portal oficial."
            )

        else:

            st.success(
                f"Se encontraron {len(resultados)} resultado(s)."
            )

            for indice, norma in enumerate(resultados):

                titulo = norma.get(
                    "titulo", "Documento sin título"
                )

                url_norma = norma.get("url", "")
                fragmento = norma.get("fragmento", "")
                es_oficial = norma.get("oficial", False)

                with st.container(border=True):

                    st.markdown(f"**{indice + 1}. {titulo}**")

                    if es_oficial:
                        st.success("Fuente oficial priorizada")
                    else:
                        st.caption(
                            "Fuente complementaria: verifica "
                            "la información en un portal oficial."
                        )

                    if fragmento:
                        st.write(fragmento)
                    else:
                        st.caption(
                            "El buscador no proporcionó un "
                            "fragmento descriptivo."
                        )

                    if url_norma:
                        st.link_button(
                            "🌐 Abrir documento o fuente original",
                            url_norma,
                            width="stretch",
                        )

                    clave_previa = (
                        f"previa_norma_{indice}_"
                        f"{abs(hash(url_norma))}"
                    )

                    if st.button(
                        "📄 Consultar vista previa del contenido",
                        key=f"btn_{clave_previa}",
                        width="stretch",
                        disabled=not bool(url_norma),
                    ):

                        try:
                            with st.spinner(
                                "Extrayendo el contenido de la página..."
                            ):
                                previa = extraer_previsualizacion(
                                    url_norma
                                )

                            st.session_state[
                                clave_previa
                            ] = previa

                        except Exception as error:
                            st.session_state[
                                clave_previa + "_error"
                            ] = str(error)

                    previa_guardada = st.session_state.get(
                        clave_previa
                    )

                    error_previa = st.session_state.get(
                        clave_previa + "_error"
                    )

                    if error_previa:
                        st.warning(
                            "No fue posible extraer la página: "
                            + error_previa
                        )

                    if previa_guardada:

                        st.markdown("**Información de la página**")

                        st.write(
                            previa_guardada.get("titulo", "")
                        )

                        descripcion_previa = previa_guardada.get(
                            "descripcion", ""
                        )

                        if descripcion_previa:
                            st.write(descripcion_previa)

                        texto_previo = previa_guardada.get(
                            "texto", ""
                        )

                        if texto_previo:
                            st.text_area(
                                "Contenido extraído",
                                value=texto_previo,
                                height=250,
                                key=f"texto_{clave_previa}",
                                disabled=True,
                            )
                        else:
                            st.info(
                                "No se pudo extraer texto HTML. "
                                "Consulta el documento original "
                                "en el enlace anterior."
                            )

                        url_final = previa_guardada.get("url", "")

                        if url_final and url_final != url_norma:
                            st.markdown(
                                f"URL final de la página: {url_final}"
                            )

    st.markdown("---")


    # ==========================================================
    # CONFIGURACIÓN
    # ==========================================================

    st.subheader("⚙️ Configuración actual del agente")

    c1, c2, c3 = st.columns(3)

    with c1:
        _tarjeta("🤖", "Modelo Ollama", OLLAMA_MODEL)

    with c2:
        _tarjeta("🌐", "Servidor Ollama", OLLAMA_URL)

    with c3:
        _tarjeta(
            "📅",
            "Periodo por defecto",
            f"Últimos {DIAS_REVISION} días"
        )

    st.write("")

    # ==========================================================
    # FILTRO DE FECHAS + BOTÓN EJECUTAR
    # ==========================================================

    st.markdown("### 🚀 Ejecutar vigilancia normativa")

    st.info(
        """
        El agente realizará las siguientes acciones:

        1. Consulta las fuentes oficiales de las entidades que elijas.
        2. Detecta documentos normativos.
        3. Descarta los que estén fuera del periodo que elijas.
        4. Filtra posibles normas relacionadas con la empresa.
        5. Envía los candidatos a Ollama y analiza su posible aplicabilidad.
        6. Guarda los hallazgos nuevos en la base de datos.
        7. Los deja pendientes para revisión humana.
        """
    )

    st.markdown("#### 🏛️ Entidades a consultar")

    entidades_sel, resumen_entidades, error_entidades = (
        _selector_entidades()
    )

    st.markdown("#### 📅 Periodo a consultar")

    fecha_desde, fecha_hasta, descripcion_rango, error_rango = (
        _selector_rango()
    )

    max_enlaces = st.number_input(
        "Máximo de documentos a analizar por fuente",
        min_value=5,
        max_value=500,
        value=int(MAX_ENLACES_POR_FUENTE),
        step=5,
        help=(
            "Si consultas varios meses o años, sube este valor para que "
            "no se queden documentos sin analizar. Más documentos = más "
            "tiempo de ejecución en Ollama."
        ),
        key="agente_max_enlaces"
    )

    if error_entidades:

        st.error(error_entidades)

    if error_rango:

        st.error(error_rango)

    else:

        st.markdown(
            f"""
            <div class="agente-rango">
                <b>Entidades:</b> {resumen_entidades or "—"}<br>
                <b>Periodo seleccionado:</b> {descripcion_rango}<br>
                <b>Desde:</b> {_fmt(fecha_desde)}
                &nbsp;&nbsp;<b>Hasta:</b> {_fmt(fecha_hasta)}
            </div>
            """,
            unsafe_allow_html=True
        )

        if (fecha_hasta - fecha_desde).days > 366:

            st.warning(
                "Es un rango amplio. La ejecución puede tardar bastante "
                "porque Ollama analizará más documentos. Además, el agente "
                "solo lee lo que cada fuente muestra en su página principal "
                "de listado; los documentos antiguos que la fuente no "
                "publique ahí no aparecerán."
            )

    ejecutar = st.button(
        "🤖 EJECUTAR AGENTE AHORA",
        type="primary",
        width="stretch",
        disabled=bool(error_rango or error_entidades)
    )

    if ejecutar and not error_rango and not error_entidades:

        st.session_state["ejecutando_agente"] = True

        progreso = st.status(
            "🤖 Ejecutando agente de vigilancia normativa...",
            expanded=True
        )

        try:

            progreso.write(
                f"📅 Periodo: {_fmt(fecha_desde)} a {_fmt(fecha_hasta)}"
            )

            progreso.write(f"🏛️ Entidades: {resumen_entidades}")

            progreso.write(
                "🔎 Consultando fuentes oficiales..."
            )

            resultado = ejecutar_vigilancia(
                fecha_desde=fecha_desde,
                fecha_hasta=fecha_hasta,
                max_enlaces_por_fuente=int(max_enlaces),
                entidades=entidades_sel
            )

            progreso.write(
                "📊 Procesamiento de documentos terminado."
            )

            progreso.write(
                "💾 Guardando hallazgos en PostgreSQL..."
            )

            progreso.update(
                label="✅ Ejecución finalizada",
                state="complete",
                expanded=False
            )

            st.session_state["ultimo_resultado_agente"] = resultado
            st.session_state["ejecutando_agente"] = False

            st.success(
                "El agente terminó correctamente."
            )

            # ==================================================
            # RESULTADO DE LA EJECUCIÓN
            # ==================================================

            st.markdown("### 📊 Resultado de la ejecución")

            r1, r2, r3, r4 = st.columns(4)

            with r1:
                st.metric(
                    "Fuentes consultadas",
                    resultado.get("fuentes_consultadas", 0)
                )

            with r2:
                st.metric(
                    "Documentos encontrados",
                    resultado.get("documentos_encontrados", 0)
                )

            with r3:
                st.metric(
                    "Hallazgos nuevos",
                    resultado.get("hallazgos_nuevos", 0)
                )

            with r4:
                st.metric(
                    "Errores",
                    len(resultado.get("errores", []))
                )

            errores = resultado.get("errores", [])

            if errores:

                st.warning(
                    "La ejecución terminó con algunos errores."
                )

                with st.expander("⚠️ Ver errores"):

                    for error in errores:
                        st.error(str(error))

            else:

                st.success(
                    "No se presentaron errores durante la ejecución."
                )

        except Exception as error:

            st.session_state["ejecutando_agente"] = False

            progreso.update(
                label="❌ Error durante la ejecución",
                state="error",
                expanded=True
            )

            st.error(
                "No fue posible ejecutar el agente."
            )

            st.exception(error)

    # ==========================================================
    # ÚLTIMO RESULTADO
    # ==========================================================

    ultimo_resultado = st.session_state.get("ultimo_resultado_agente")

    if ultimo_resultado:

        st.markdown("---")

        st.subheader("📌 Última ejecución")

        errores = ultimo_resultado.get("errores", [])

        estado_texto = "OK CON ERRORES" if errores else "OK"

        rango_txt = ""

        if ultimo_resultado.get("fecha_desde"):
            rango_txt = (
                f"<br><b>Periodo consultado:</b> "
                f"{ultimo_resultado['fecha_desde']} a "
                f"{ultimo_resultado['fecha_hasta']}"
            )

        st.markdown(
            f"""
            <div class="agente-status agente-ok">
                <b>Estado:</b>
                {estado_texto}
                {rango_txt}
            </div>
            """,
            unsafe_allow_html=True
        )

    # ==========================================================
    # ESTADÍSTICAS DE HALLAZGOS
    # ==========================================================

    hallazgos = cargar_hallazgos_normativos()

    st.markdown("---")

    st.subheader("🔎 Estado de los hallazgos")

    total_hallazgos = len(hallazgos)

    pendientes = 0
    aplican = 0
    no_aplican = 0
    analisis = 0

    if not hallazgos.empty:

        estados = (
            hallazgos["estado"]
            .fillna("")
            .astype(str)
            .str.upper()
        )

        pendientes = int((estados == "PENDIENTE_REVISION").sum())
        aplican = int((estados == "APLICA").sum())
        no_aplican = int((estados == "NO_APLICA").sum())
        analisis = int((estados == "EN_ANALISIS").sum())

    c1, c2, c3, c4, c5 = st.columns(5)

    with c1:
        st.metric("Total", total_hallazgos)

    with c2:
        st.metric("Pendientes", pendientes)

    with c3:
        st.metric("Aplican", aplican)

    with c4:
        st.metric("No aplican", no_aplican)

    with c5:
        st.metric("En análisis", analisis)

    # ==========================================================
    # HALLAZGOS
    # ==========================================================

    st.markdown("---")

    st.subheader("📋 Últimos hallazgos detectados")

    if hallazgos.empty:

        st.info("Todavía no existen hallazgos registrados.")

    else:

        columnas = [
            "id",
            "titulo",
            "tipo_norma",
            "numero_norma",
            "fecha_norma",
            "entidad",
            "nivel_aplicabilidad",
            "estado",
            "fecha_detectado",
        ]

        columnas = [c for c in columnas if c in hallazgos.columns]

        st.dataframe(
            hallazgos[columnas].copy(),
            width="stretch",
            hide_index=True
        )

        st.markdown("### 🔍 Detalle de hallazgos")

        for _, hallazgo in hallazgos.head(20).iterrows():

            titulo = _valor(hallazgo.get("titulo"))

            estado = _valor(
                hallazgo.get("estado", "PENDIENTE_REVISION")
            )

            with st.expander(f"📌 {titulo} | {estado}"):

                c1, c2 = st.columns(2)

                with c1:

                    st.write(
                        "**Tipo de norma:**",
                        _valor(hallazgo.get("tipo_norma"))
                    )

                    st.write(
                        "**Número:**",
                        _valor(hallazgo.get("numero_norma"))
                    )

                    st.write(
                        "**Fecha:**",
                        _valor(hallazgo.get("fecha_norma"))
                    )

                    st.write(
                        "**Entidad:**",
                        _valor(hallazgo.get("entidad"))
                    )

                with c2:

                    st.write(
                        "**Nivel de aplicabilidad:**",
                        _valor(hallazgo.get("nivel_aplicabilidad"))
                    )

                    st.write("**Estado:**", estado)

                    st.write(
                        "**Detectado:**",
                        _valor(hallazgo.get("fecha_detectado"))
                    )

                st.write("**Descripción:**")
                st.write(_valor(hallazgo.get("descripcion")))

                st.write("**Aplicabilidad:**")
                st.write(_valor(hallazgo.get("aplicabilidad")))

                st.write("**Obligaciones:**")
                st.write(_valor(hallazgo.get("obligaciones")))

                st.write("**Acciones sugeridas:**")
                st.write(_valor(hallazgo.get("acciones_sugeridas")))

                url = _valor(hallazgo.get("fuente_url"))

                if url:
                    st.markdown(f"[🌐 Consultar fuente oficial]({url})")

    # ==========================================================
    # HISTORIAL
    # ==========================================================

    st.markdown("---")

    st.subheader("🕘 Historial de ejecuciones")

    ejecuciones = cargar_ultimas_ejecuciones()

    if ejecuciones.empty:

        st.info("Todavía no existen ejecuciones registradas.")

    else:

        columnas = [
            "id",
            "fecha_inicio",
            "fecha_fin",
            "fuentes_consultadas",
            "documentos_encontrados",
            "hallazgos_nuevos",
            "estado",
        ]

        columnas = [c for c in columnas if c in ejecuciones.columns]

        st.dataframe(
            ejecuciones[columnas],
            width="stretch",
            hide_index=True
        )
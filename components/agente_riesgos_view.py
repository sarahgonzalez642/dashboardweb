import json
import re
import unicodedata

import pandas as pd
import streamlit as st

from database.agente_riesgos_db import (
    ESTADO_DESCARTADA,
    ESTADO_PENDIENTE,
    ESTADO_REALIZADA,
    ESTADO_SUGERIDA,
    actualizar_estado,
    crear_accion,
    inicializar_tabla_acciones,
    listar_acciones,
    mapa_acciones_por_riesgo,
    obtener_accion_activa_por_riesgo,
    vincular_capacitacion,
)

from utils.agente_riesgos import (
    DURACION,
    ETIQUETA_PUNTAJE,
    NOMBRE_CATEGORIA,
    TIPO_ACTIVIDAD,
    TIPO_CAPACITACION,
    TIPO_CHARLA,
    analizar_matriz,
    construir_contenido,
    pasos_actividad,
    recomendar,
    texto_charla,
)

from utils.capacitaciones_core import (
    crear_capacitacion_pendiente,
    link_asistencia,
    siguiente_id,
)

from utils.generador_pptx import (
    generar_presentacion
)


# ============================================================
# CONFIGURACIÓN
# ============================================================

TIPOS = [
    TIPO_CAPACITACION,
    TIPO_CHARLA,
    TIPO_ACTIVIDAD,
]

ICONO = {
    TIPO_CAPACITACION: "🎓",
    TIPO_CHARLA: "🗣️",
    TIPO_ACTIVIDAD: "🛠️",
}

UMBRALES = {
    "Solo nivel I (no aceptable)": 4,
    "Niveles I y II": 3,
    "Niveles I, II y III": 2,
    "Niveles I a IV": 1,
    "Todos (incluye sin nivel detectado)": 0,
}


# ============================================================
# ESTILOS
# ============================================================

def _mostrar_estilos():

    st.markdown(
        """
        <style>

        .riesgo-procesado {
            background-color: #E8F5E9;
            border-left: 5px solid #2E7D32;
            padding: 10px;
            border-radius: 5px;
            margin-bottom: 10px;
        }

        .riesgo-pendiente {
            background-color: #FFF8E1;
            border-left: 5px solid #FFB300;
            padding: 10px;
            border-radius: 5px;
            margin-bottom: 10px;
        }

        .riesgo-bloqueado {
            background-color: #FFEBEE;
            border-left: 5px solid #C62828;
            padding: 10px;
            border-radius: 5px;
            margin-bottom: 10px;
        }

        </style>
        """,
        unsafe_allow_html=True
    )


# ============================================================
# SLUG
# ============================================================

def _slug(texto):

    t = unicodedata.normalize(
        "NFKD",
        str(texto)
    )

    t = "".join(
        c
        for c in t
        if not unicodedata.combining(c)
    )

    return re.sub(
        r"[^A-Za-z0-9]+",
        "_",
        t
    ).strip("_")[:50] or "tema"


# ============================================================
# EJECUTAR PLAN
# ============================================================

def _ejecutar_plan(
    item,
    tipo,
    tema,
    usar_ia,
    autor
):

    """
    Genera la acción para un riesgo.

    IMPORTANTE:

    Antes de crearla se verifica nuevamente
    que el riesgo no tenga una acción activa.

    Esto evita duplicados incluso si dos
    procesos intentan generar la misma acción.
    """

    # ========================================================
    # SEGURIDAD CONTRA DUPLICADOS
    # ========================================================

    existente = (
        obtener_accion_activa_por_riesgo(
            item["ref"]
        )
    )

    if existente:

        raise ValueError(
            "Este riesgo ya fue utilizado. "
            f"Ya existe la acción #{existente['id']} "
            f"de tipo «{existente['tipo']}» "
            f"con el tema «{existente['tema']}». "
            "No se puede generar nuevamente."
        )

    # ========================================================
    # RECOMENDACIÓN
    # ========================================================

    rec = recomendar(
        item
    )

    contenido, aviso = construir_contenido(
        item,
        tema=tema,
        usar_ia=usar_ia
    )

    es_cap = (
        tipo == TIPO_CAPACITACION
    )

    # ========================================================
    # CREAR ACCIÓN
    # ========================================================

    accion_id = crear_accion(

        {

            "riesgo_ref":
                item["ref"],

            "riesgo_texto":
                item["texto"][:2000],

            "nivel":
                item["nivel_txt"],

            "categoria":
                item["categoria"],

            "tipo":
                tipo,

            "tema":
                tema,

            "justificacion":
                rec["justificacion"],

            "detalle":
                contenido,

            "estado":
                (
                    ESTADO_PENDIENTE
                    if es_cap
                    else ESTADO_SUGERIDA
                ),

            "creado_por":
                autor,
        }
    )

    resultado = {

        "tipo":
            tipo,

        "tema":
            tema,

        "aviso":
            aviso,

        "accion_id":
            accion_id,

        "riesgo_ref":
            item["ref"],
    }

    # ========================================================
    # CAPACITACIÓN
    # ========================================================

    if es_cap:

        cap_id = siguiente_id()

        pptx = generar_presentacion(

            contenido,
            item,
            link_asistencia(
                cap_id
            ),
            DURACION[
                TIPO_CAPACITACION
            ]
        )

        nombre_archivo = (
            f"Capacitacion_"
            f"{_slug(tema)}.pptx"
        )

        crear_capacitacion_pendiente(

            cap_id,
            tema,
            nombre_archivo,
            pptx,
            accion_id,
            origen=(
                f"Riesgo "
                f"{item['ref']}: "
                f"{item['titulo'][:120]}"
            ),
        )

        vincular_capacitacion(
            accion_id,
            cap_id
        )

        resultado.update(

            {

                "cap_id":
                    cap_id,

                "pptx":
                    pptx,

                "archivo":
                    nombre_archivo,
            }
        )

    return resultado


# ============================================================
# GUARDAR RESULTADOS
# ============================================================

def _guardar_resultados(lista):

    st.session_state[
        "agente_resultados"
    ] = (
        st.session_state.get(
            "agente_resultados",
            []
        )
        +
        lista
    )


# ============================================================
# MOSTRAR RESULTADOS
# ============================================================

def _mostrar_resultados():

    resultados = (
        st.session_state.get(
            "agente_resultados",
            []
        )
    )

    if not resultados:
        return

    st.markdown(
        "##### ✅ Resultado del agente"
    )

    for i, r in enumerate(
        resultados
    ):

        if r.get("error"):

            st.error(
                f"❌ {r.get('tema', 'Riesgo')}: "
                f"{r['error']}"
            )

            continue

        if (
            r["tipo"]
            ==
            TIPO_CAPACITACION
        ):

            st.success(

                f"🎓 **{r['tema']}** "
                f"quedó creada como "
                f"*pendiente de programar* "
                f"(capacitación #{r['cap_id']}). "
                f"Ve al módulo de Capacitaciones "
                f"para poner la fecha y elegir "
                f"los asistentes."
            )

            st.download_button(

                f"📥 Descargar presentación "
                f"({r['archivo']})",

                data=r["pptx"],

                file_name=r[
                    "archivo"
                ],

                mime=(
                    "application/vnd.openxmlformats-"
                    "officedocument.presentationml.presentation"
                ),

                key=(
                    f"agente_dl_"
                    f"{r['accion_id']}_"
                    f"{i}"
                ),
            )

        else:

            st.success(

                f"{ICONO[r['tipo']]} "
                f"{r['tipo']} registrada: "
                f"**{r['tema']}**."
            )

        if r.get("aviso"):

            st.warning(
                r["aviso"]
            )

    col_a, col_b = st.columns(
        2
    )

    with col_a:

        if st.button(
            "🎓 Ir al módulo de Capacitaciones",
            key="agente_ir_caps"
        ):

            st.session_state[
                "pagina_actual"
            ] = "capacitaciones"

            st.rerun()

    with col_b:

        if st.button(
            "🧹 Limpiar resultados",
            key="agente_limpiar"
        ):

            st.session_state[
                "agente_resultados"
            ] = []

            st.rerun()


# ============================================================
# TAB AUTOMÁTICO
# ============================================================

def _tab_automatico(
    items,
    autor
):

    st.caption(
        "El agente revisa toda la matriz, "
        "clasifica cada riesgo y propone "
        "la acción correspondiente."
    )

    st.info(
        "ℹ️ Los riesgos que ya fueron utilizados "
        "NO se eliminan de la matriz. "
        "Permanecen visibles y aparecen marcados "
        "como procesados. Además, el sistema "
        "impide generar nuevamente una acción "
        "para ellos."
    )

    # ========================================================
    # FILTROS
    # ========================================================

    c1, c2 = st.columns(
        [2, 1]
    )

    with c1:

        umbral = st.selectbox(

            "Analizar riesgos con nivel",

            list(
                UMBRALES.keys()
            ),

            index=1,

            key="agente_umbral"
        )

    with c2:

        usar_ia = st.checkbox(

            "🧠 Mejorar contenido con IA local (Ollama)",

            value=False,

            key="agente_ia_auto"
        )

    minimo = UMBRALES[
        umbral
    ]

    # ========================================================
    # OBTENER ACCIONES ACTIVAS
    # ========================================================

    acciones = (
        mapa_acciones_por_riesgo()
    )

    # ========================================================
    # CONTADORES
    # ========================================================

    total_riesgos = 0
    ya_procesados = 0
    disponibles = 0

    for item in items:

        if item["puntaje"] >= minimo:

            total_riesgos += 1

            if (
                item["ref"]
                in acciones
            ):

                ya_procesados += 1

            else:

                disponibles += 1

    # ========================================================
    # MÉTRICAS
    # ========================================================

    m1, m2, m3 = st.columns(
        3
    )

    m1.metric(
        "🔎 Riesgos encontrados",
        total_riesgos
    )

    m2.metric(
        "🟢 Ya procesados",
        ya_procesados
    )

    m3.metric(
        "🟡 Disponibles",
        disponibles
    )

    st.markdown(
        "---"
    )

    # ========================================================
    # CONSTRUIR TABLA
    # ========================================================

    filas = []

    indices_validos = []

    for indice, item in enumerate(
        items
    ):

        if (
            item["puntaje"]
            <
            minimo
        ):
            continue

        accion_existente = (
            acciones.get(
                item["ref"]
            )
        )

        if accion_existente:

            estado = "🟢 YA GENERADO"

            tipo_anterior = (
                accion_existente.get(
                    "tipo",
                    ""
                )
            )

            tema_anterior = (
                accion_existente.get(
                    "tema",
                    ""
                )
            )

            detalle_estado = (
                f"{ICONO.get(tipo_anterior, '📌')} "
                f"{tipo_anterior}: "
                f"{tema_anterior}"
            )

            generar = False

        else:

            estado = "🟡 DISPONIBLE"

            detalle_estado = (
                "Puede generar acción"
            )

            generar = False

        rec = recomendar(
            item
        )

        filas.append(

            {

                "Generar":
                    generar,

                "Estado":
                    estado,

                "ID":
                    item["ref"],

                "Riesgo":
                    item["titulo"][:110],

                "Nivel":
                    item["nivel_txt"]
                    or "—",

                "Categoría":
                    NOMBRE_CATEGORIA.get(
                        item["categoria"],
                        ""
                    ),

                "Recomendación":
                    (
                        ICONO[
                            rec["tipo"]
                        ]
                        +
                        " "
                        +
                        rec["tipo"]
                    ),

                "Tema recomendado":
                    rec["tema"],

                "Resultado anterior":
                    detalle_estado,
            }
        )

        indices_validos.append(
            indice
        )

    df_tabla = pd.DataFrame(
        filas
    )

    if df_tabla.empty:

        st.info(
            "No hay riesgos que coincidan "
            "con el filtro seleccionado."
        )

        return

    # ========================================================
    # TABLA
    # ========================================================

    editado = st.data_editor(

        df_tabla,

        hide_index=True,

        width="stretch",

        disabled=[
            "Estado",
            "ID",
            "Riesgo",
            "Nivel",
            "Categoría",
            "Recomendación",
            "Tema recomendado",
            "Resultado anterior",
        ],

        column_config={

            "Generar":
                st.column_config.CheckboxColumn(
                    "🚀 Generar",
                    help=(
                        "Marca únicamente "
                        "riesgos disponibles."
                    )
                ),

            "Estado":
                st.column_config.TextColumn(
                    "Estado"
                ),

            "ID":
                st.column_config.TextColumn(
                    "ID"
                ),

            "Riesgo":
                st.column_config.TextColumn(
                    "Riesgo",
                    width="large"
                ),

            "Nivel":
                st.column_config.TextColumn(
                    "Nivel"
                ),

            "Categoría":
                st.column_config.TextColumn(
                    "Categoría"
                ),

            "Recomendación":
                st.column_config.TextColumn(
                    "Recomendación"
                ),

            "Tema recomendado":
                st.column_config.TextColumn(
                    "Tema recomendado",
                    width="large"
                ),

            "Resultado anterior":
                st.column_config.TextColumn(
                    "Resultado anterior",
                    width="large"
                ),
        },

        key=(
            "agente_tabla_"
            f"{minimo}_"
            f"{len(df_tabla)}"
        ),
    )

    # ========================================================
    # OBTENER SELECCIONADOS
    # ========================================================

    elegidos = []

    for posicion in (
        editado.index[
            editado["Generar"]
            == True
        ]
    ):

        indice_original = (
            indices_validos[
                posicion
            ]
        )

        item = items[
            indice_original
        ]

        # -----------------------------------------------
        # SEGURIDAD:
        # VOLVER A COMPROBAR BD
        # -----------------------------------------------

        if (
            obtener_accion_activa_por_riesgo(
                item["ref"]
            )
        ):

            st.warning(

                f"⚠️ El riesgo "
                f"**{item['ref']}** ya tiene "
                f"una acción generada y "
                "no será procesado nuevamente."
            )

            continue

        elegidos.append(
            item
        )

    st.write(
        f"**{len(elegidos)}** "
        "riesgo(s) nuevo(s) seleccionado(s)."
    )

    # ========================================================
    # BOTÓN GENERAR
    # ========================================================

    if st.button(

        "🚀 Generar plan para los seleccionados",

        type="primary",

        disabled=not elegidos,

        key="agente_btn_auto"

    ):

        resultados = []

        barra = st.progress(
            0.0,
            text="Generando…"
        )

        for n, item in enumerate(
            elegidos,
            1
        ):

            rec = recomendar(
                item
            )

            try:

                resultado = _ejecutar_plan(

                    item,

                    rec["tipo"],

                    rec["tema"],

                    usar_ia,

                    autor
                )

                resultados.append(
                    resultado
                )

            except Exception as error:

                resultados.append(

                    {

                        "tipo":
                            rec["tipo"],

                        "tema":
                            rec["tema"],

                        "error":
                            str(error),

                        "accion_id":
                            -n,

                        "riesgo_ref":
                            item["ref"],
                    }
                )

            barra.progress(

                n / len(
                    elegidos
                ),

                text=(
                    f"Procesado "
                    f"{n} de "
                    f"{len(elegidos)}"
                )
            )

        barra.empty()

        _guardar_resultados(
            resultados
        )

        st.rerun()


# ============================================================
# TAB MANUAL
# ============================================================

def _tab_manual(
    items,
    autor
):

    st.caption(
        "Elige un riesgo de la matriz. "
        "El agente te dice qué recomienda "
        "y tú apruebas."
    )

    st.info(
        "ℹ️ Los riesgos ya procesados permanecen "
        "en la matriz, pero no pueden volver "
        "a generar una acción mientras exista "
        "una acción activa."
    )

    # ========================================================
    # ACCIONES ACTIVAS
    # ========================================================

    acciones = (
        mapa_acciones_por_riesgo()
    )

    # ========================================================
    # ETIQUETAS
    # ========================================================

    etiquetas = {}

    for n, item in enumerate(
        items,
        1
    ):

        accion = acciones.get(
            item["ref"]
        )

        if accion:

            etiqueta = (

                f"🟢 YA GENERADO · "
                f"#{n} · "
                f"[{item['ref']}] "
                f"{item['titulo'][:75]} "
                f"— "
                f"{item['nivel_txt'] or 'sin nivel'}"
            )

        else:

            etiqueta = (

                f"🟡 DISPONIBLE · "
                f"#{n} · "
                f"[{item['ref']}] "
                f"{item['titulo'][:90]} "
                f"— "
                f"{item['nivel_txt'] or 'sin nivel'}"
            )

        etiquetas[
            etiqueta
        ] = item

    # ========================================================
    # SELECCIONAR
    # ========================================================

    elegido = st.selectbox(

        "Riesgo",

        list(
            etiquetas.keys()
        ),

        key="agente_sel_manual"
    )

    item = etiquetas[
        elegido
    ]

    # ========================================================
    # VERIFICAR SI YA EXISTE
    # ========================================================

    accion_existente = (
        obtener_accion_activa_por_riesgo(
            item["ref"]
        )
    )

    if accion_existente:

        st.error(

            "🚫 **Este riesgo ya fue utilizado.**\n\n"

            f"ID del riesgo: **{item['ref']}**\n\n"

            f"Acción generada: "
            f"**{accion_existente['tipo']}**\n\n"

            f"Tema: "
            f"**{accion_existente['tema']}**\n\n"

            f"Estado actual: "
            f"**{accion_existente['estado']}**\n\n"

            "No se permite generar nuevamente "
            "una acción para este mismo riesgo."
        )

        st.warning(
            "El riesgo permanece en la matriz "
            "para conservar la trazabilidad."
        )

        # ----------------------------------------------------
        # MOSTRAR INFORMACIÓN PERO BLOQUEAR GENERACIÓN
        # ----------------------------------------------------

        rec = recomendar(
            item
        )

        st.markdown(
            f"""
            <div class="riesgo-procesado">

            <strong>🟢 Riesgo ya procesado</strong><br><br>

            <strong>Riesgo:</strong>
            {item['titulo']}<br>

            <strong>Recomendación original:</strong>
            {ICONO[rec['tipo']]} {rec['tipo']}<br>

            <strong>Acción realizada:</strong>
            {accion_existente['tipo']}<br>

            <strong>Tema:</strong>
            {accion_existente['tema']}<br>

            </div>
            """,
            unsafe_allow_html=True
        )

        return

    # ========================================================
    # RECOMENDACIÓN
    # ========================================================

    rec = recomendar(
        item
    )

    st.info(

        f"**Recomendación del agente: "
        f"{ICONO[rec['tipo']]} "
        f"{rec['tipo']}**\n\n"

        f"{rec['justificacion']}\n\n"

        f"Categoría detectada: "
        f"**{rec['nombre_categoria']}** · "

        f"Nivel: "
        f"**{ETIQUETA_PUNTAJE[item['puntaje']]}**"
    )

    # ========================================================
    # TIPO Y TEMA
    # ========================================================

    col1, col2 = st.columns(
        [1, 2]
    )

    with col1:

        tipo = st.radio(

            "Acción a ejecutar",

            TIPOS,

            index=TIPOS.index(
                rec["tipo"]
            ),

            key=(
                f"agente_tipo_"
                f"{item['ref']}"
            )
        )

    with col2:

        tema = st.text_input(

            "Tema",

            value=rec["tema"],

            key=(
                f"agente_tema_"
                f"{item['ref']}"
            )
        )

    # ========================================================
    # IA
    # ========================================================

    usar_ia = st.checkbox(

        "🧠 Mejorar contenido "
        "con IA local (Ollama)",

        value=False,

        key="agente_ia_manual"
    )

    # ========================================================
    # APROBAR
    # ========================================================

    if st.button(

        "✅ Aprobar y generar",

        type="primary",

        key="agente_btn_manual"

    ):

        if not tema.strip():

            st.error(
                "Escribe el tema."
            )

            return

        # ----------------------------------------------------
        # SEGUNDA VALIDACIÓN
        # ----------------------------------------------------

        accion_existente = (
            obtener_accion_activa_por_riesgo(
                item["ref"]
            )
        )

        if accion_existente:

            st.error(

                "🚫 No se puede generar "
                "nuevamente esta acción. "

                f"El riesgo {item['ref']} "
                "ya tiene una acción activa."
            )

            return

        with st.spinner(
            "Generando plan…"
        ):

            try:

                resultado = (
                    _ejecutar_plan(

                        item,

                        tipo,

                        tema.strip(),

                        usar_ia,

                        autor
                    )
                )

            except Exception as error:

                resultado = {

                    "tipo":
                        tipo,

                    "tema":
                        tema,

                    "error":
                        str(error),

                    "accion_id":
                        -1,

                    "riesgo_ref":
                        item["ref"],
                }

        _guardar_resultados(
            [resultado]
        )

        st.rerun()


# ============================================================
# TAB HISTORIAL
# ============================================================

def _tab_historial():

    df = listar_acciones()

    if df.empty:

        st.info(
            "Aún no hay acciones generadas "
            "por el agente."
        )

        return

    # ========================================================
    # TABLA HISTORIAL
    # ========================================================

    columnas = [
        "id",
        "riesgo_ref",
        "tipo",
        "tema",
        "estado",
        "capacitacion_id",
        "creado_por",
        "fecha_creacion",
    ]

    columnas_existentes = [
        c
        for c in columnas
        if c in df.columns
    ]

    vista = (
        df[
            columnas_existentes
        ]
        .copy()
    )

    st.dataframe(
        vista,
        hide_index=True,
        width="stretch"
    )

    # ========================================================
    # CHARLAS / ACTIVIDADES PENDIENTES
    # ========================================================

    sueltas = df[

        (
            df["tipo"]
            !=
            TIPO_CAPACITACION
        )

        &

        (
            df["estado"]
            ==
            ESTADO_SUGERIDA
        )

    ]

    if sueltas.empty:

        return

    st.markdown(
        "##### 🗂️ Charlas y actividades por ejecutar"
    )

    for _, fila in (
        sueltas.iterrows()
    ):

        detalle = (
            fila["detalle"]
        )

        if isinstance(
            detalle,
            str
        ):

            try:

                detalle = json.loads(
                    detalle
                )

            except ValueError:

                detalle = {}

        if (
            not isinstance(
                detalle,
                dict
            )
            or
            not detalle
        ):

            continue

        with st.expander(

            f"{ICONO.get(fila['tipo'], '📌')} "
            f"{fila['tipo']} · "
            f"{fila['tema']}"

        ):

            st.caption(

                "Riesgo origen: "
                f"{str(fila['riesgo_texto'])[:250]}"
            )

            st.markdown(

                texto_charla(
                    detalle
                )

                if fila["tipo"]
                ==
                TIPO_CHARLA

                else

                pasos_actividad(
                    detalle
                )
            )

            b1, b2 = st.columns(
                2
            )

            with b1:

                if st.button(

                    "✅ Marcar como realizada",

                    key=(
                        f"agente_real_"
                        f"{fila['id']}"
                    )
                ):

                    actualizar_estado(
                        fila["id"],
                        ESTADO_REALIZADA
                    )

                    st.rerun()

            with b2:

                if st.button(

                    "🗑️ Descartar",

                    key=(
                        f"agente_desc_"
                        f"{fila['id']}"
                    )
                ):

                    actualizar_estado(
                        fila["id"],
                        ESTADO_DESCARTADA
                    )

                    st.rerun()


# ============================================================
# ENTRADA PRINCIPAL
# ============================================================

def render_agente_riesgos(
    df
):

    usuario = (
        st.session_state.get(
            "usuario_actual"
        )
        or {}
    )

    # ========================================================
    # VALIDAR PERMISOS
    # ========================================================

    if usuario.get(
        "rol"
    ) not in (
        "Super Admin",
        "Admin"
    ):

        return

    _mostrar_estilos()

    st.markdown(
        "---"
    )

    st.subheader(
        "🤖 Agente de mitigación de riesgos"
    )

    # ========================================================
    # MATRIZ VACÍA
    # ========================================================

    if (
        df is None
        or
        df.empty
    ):

        st.info(
            "Cuando la matriz tenga registros, "
            "el agente podrá analizarlos."
        )

        return

    # ========================================================
    # INICIALIZAR BD
    # ========================================================

    try:

        inicializar_tabla_acciones()

    except Exception as error:

        st.error(
            "No se pudo preparar la tabla "
            f"del agente: {error}"
        )

        return

    # ========================================================
    # ANALIZAR MATRIZ
    # ========================================================

    items, cols = (
        analizar_matriz(
            df
        )
    )

    autor = usuario.get(
        "nombre",
        ""
    )

    # ========================================================
    # COLUMNAS DETECTADAS
    # ========================================================

    with st.expander(
        "🔎 Columnas detectadas en la matriz"
    ):

        st.caption(

            "Si alguna quedó vacía o equivocada, "
            "avísame los nombres reales de tus "
            "columnas para ajustar la detección."
        )

        st.json(
            {
                k:
                [
                    str(c)
                    for c in v
                ]

                for k, v in cols.items()
            }
        )

    # ========================================================
    # PESTAÑAS
    # ========================================================

    tab_auto, tab_manual, tab_hist = (
        st.tabs(
            [
                "⚡ Automático",
                "✋ Manual",
                "📜 Historial",
            ]
        )
    )

    with tab_auto:

        _tab_automatico(
            items,
            autor
        )

    with tab_manual:

        _tab_manual(
            items,
            autor
        )

    with tab_hist:

        _tab_historial()

    # ========================================================
    # RESULTADOS
    # ========================================================

    _mostrar_resultados()
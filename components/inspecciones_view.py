
import streamlit as st
import pandas as pd

from datetime import date, timedelta

from database.inspecciones_db import (
    crear_inspeccion,
    listar_inspecciones,
    obtener_inspeccion,
    actualizar_hallazgo,
    actualizar_estado_inspeccion,
    agregar_hallazgo,
    agregar_evidencia
)

from utils.permisos import puede_editar_modulo


# ============================================================
# LISTAS DE VERIFICACIÓN POR TIPO DE INSPECCIÓN
# ============================================================

TIPOS = {

    "Áreas de trabajo": [

        "Orden y aseo del área",
        "Pisos, pasillos y superficies en buen estado",
        "Iluminación suficiente",
        "Ventilación adecuada",
        "Señalización y demarcación visible",
        "Rutas de evacuación despejadas",
        "Instalaciones eléctricas seguras",
        "Condiciones ergonómicas adecuadas"

    ],

    "Herramientas y equipos": [

        "Herramientas en buen estado",
        "Guardas y protecciones instaladas",
        "Cables, enchufes y conexiones sin daños",
        "Equipos con mantenimiento vigente",
        "Herramientas adecuadas para la tarea",
        "Elementos defectuosos identificados y retirados"

    ],

    "Extintores": [

        "Extintor ubicado y señalizado correctamente",
        "Acceso libre y sin obstrucciones",
        "Manómetro en rango operativo",
        "Pasador y sello de seguridad íntegros",
        "Manguera y boquilla en buen estado",
        "Tarjeta de inspección actualizada",
        "Recarga y mantenimiento vigentes",
        "Gabinete o soporte en buen estado"

    ],

    "Botiquines": [

        "Botiquín señalizado y accesible",
        "Inventario de elementos disponible",
        "Elementos limpios y en buen estado",
        "Insumos vigentes y no vencidos",
        "Botiquín completo según inventario definido",
        "Registro de inspección actualizado"

    ],

    "Locativas": [

        "Paredes, techos y cielorrasos en buen estado",
        "Escaleras, barandas y pasamanos seguros",
        "Puertas y ventanas en buen estado",
        "Baños y zonas comunes en condiciones higiénicas",
        "Drenajes y desagües funcionales",
        "Ausencia de filtraciones y humedades",
        "Almacenamiento seguro de materiales",
        "Accesos y salidas despejados"

    ]

}


# ============================================================
# VISTA PRINCIPAL
# ============================================================

def render_inspecciones(cambiar_a_dashboard=None):

    st.title("🦺 Inspecciones de seguridad")

    st.caption(
        "Registro, seguimiento de hallazgos y evidencias "
        "del Sistema Integrado de Gestión HSEQ."
    )

    puede_editar = puede_editar_modulo("inspecciones")

    registros = listar_inspecciones()

    total = len(registros)

    pendientes = sum(
        int(x["hallazgos_pendientes"] or 0)
        for x in registros
    )

    abiertas = sum(
        1 for x in registros
        if x["estado"] == "Abierta"
    )

    cerradas = sum(
        1 for x in registros
        if x["estado"] == "Cerrada"
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Inspecciones", total)

    c2.metric("Abiertas", abiertas)

    c3.metric("Hallazgos pendientes", pendientes)

    c4.metric("Cerradas", cerradas)

    st.divider()

    tab_nueva, tab_historial, tab_seguimiento = st.tabs([

        "➕ Nueva inspección",

        "📋 Historial",

        "🚩 Seguimiento de hallazgos"

    ])

    # ========================================================
    # NUEVA INSPECCIÓN
    # ========================================================

    with tab_nueva:

        if not puede_editar:

            st.info(
                "Tu usuario tiene permiso de consulta. "
                "Solicita permiso de edición al administrador "
                "para registrar inspecciones."
            )

        else:

            with st.form(
                "form_nueva_inspeccion",
                clear_on_submit=False
            ):

                st.subheader("Datos generales")

                a, b = st.columns(2)

                tipo = a.selectbox(
                    "Tipo de inspección",
                    list(TIPOS.keys())
                )

                fecha_inspeccion = b.date_input(
                    "Fecha de inspección",
                    value=date.today()
                )

                c, d = st.columns(2)

                area = c.text_input(
                    "Área / proceso *",
                    placeholder="Ej. Taller, bodega, oficinas"
                )

                ubicacion = d.text_input(
                    "Ubicación específica",
                    placeholder="Sede, piso, sección"
                )

                e, f = st.columns(2)

                inspector = e.text_input(
                    "Inspector responsable *",
                    value=str(
                        (
                            st.session_state.get(
                                "usuario_actual"
                            ) or {}
                        ).get("nombre", "")
                    )
                )

                responsable = f.text_input(
                    "Responsable del área / seguimiento"
                )

                st.divider()

                st.subheader("Lista de verificación")

                st.caption(
                    "Marca el resultado de cada criterio. "
                    "Cada 'No cumple' genera automáticamente "
                    "un hallazgo para seguimiento."
                )

                respuestas = {}

                for idx, criterio in enumerate(TIPOS[tipo]):

                    with st.container(border=True):

                        st.markdown(
                            f"**{idx + 1}. {criterio}**"
                        )

                        x, y = st.columns([1, 2])

                        respuestas[criterio] = x.selectbox(

                            "Resultado",

                            [
                                "Cumple",
                                "No cumple",
                                "No aplica"
                            ],

                            key=f"res_{tipo}_{idx}"
                        )

                        observaciones_item = y.text_input(

                            "Observación",

                            key=f"obs_{tipo}_{idx}",

                            placeholder="Detalle si aplica"
                        )

                        respuestas[
                            criterio + "__obs"
                        ] = observaciones_item

                observaciones_generales = st.text_area(
                    "Observaciones generales"
                )

                fotos = st.file_uploader(

                    "Evidencias fotográficas",

                    type=[
                        "jpg",
                        "jpeg",
                        "png",
                        "webp"
                    ],

                    accept_multiple_files=True,

                    help=(
                        "Las imágenes se guardan en "
                        "PostgreSQL junto con la inspección."
                    )
                )

                guardar = st.form_submit_button(

                    "💾 Guardar inspección",

                    type="primary",

                    use_container_width=True
                )

                if guardar:

                    if not area.strip() or not inspector.strip():

                        st.error(
                            "Completa los campos obligatorios: "
                            "área e inspector."
                        )

                    else:

                        items = [

                            {
                                "criterio": k,

                                "resultado": respuestas[k],

                                "observacion": respuestas[k + "__obs"]
                            }

                            for k in TIPOS[tipo]

                        ]

                        evidencias = [

                            {
                                "nombre": f.name,

                                "mime": f.type or "image/jpeg",

                                "contenido": f.getvalue(),

                                "descripcion": "Evidencia de inspección"
                            }

                            for f in (fotos or [])

                        ]

                        try:

                            iid, codigo = crear_inspeccion(

                                {
                                    "tipo": tipo,

                                    "fecha": fecha_inspeccion,

                                    "area": area.strip(),

                                    "ubicacion": ubicacion.strip(),

                                    "inspector": inspector.strip(),

                                    "responsable": responsable.strip(),

                                    "observaciones": (
                                        observaciones_generales.strip()
                                    )
                                },

                                items,

                                [],

                                evidencias,

                                (
                                    st.session_state.get(
                                        "usuario_actual"
                                    ) or {}
                                ).get("username")

                            )

                            st.success(
                                f"Inspección {codigo} guardada "
                                "correctamente. Se generaron "
                                "automáticamente los hallazgos "
                                "de los criterios no conformes."
                            )

                            st.session_state[
                                "inspeccion_seleccionada"
                            ] = iid

                            st.rerun()

                        except Exception as exc:

                            st.error(
                                f"No fue posible guardar la inspección: {exc}"
                            )

    # ========================================================
    # HISTORIAL
    # ========================================================

    with tab_historial:

        st.subheader("Consultar inspecciones")

        f1, f2, f3 = st.columns(3)

        filtro_tipo = f1.selectbox(

            "Tipo",

            ["Todos"] + list(TIPOS.keys()),

            key="hist_tipo"
        )

        filtro_estado = f2.selectbox(

            "Estado",

            [
                "Todos",
                "Abierta",
                "En seguimiento",
                "Cerrada"
            ],

            key="hist_estado"
        )

        busqueda = f3.text_input(
            "Buscar código, área, inspector"
        )

        f4, f5 = st.columns(2)

        desde = f4.date_input(

            "Desde",

            value=date.today() - timedelta(days=365),

            key="hist_desde"
        )

        hasta = f5.date_input(

            "Hasta",

            value=date.today(),

            key="hist_hasta"
        )

        filas = listar_inspecciones(

            filtro_tipo,

            filtro_estado,

            desde,

            hasta,

            busqueda.strip() or None

        )

        if filas:

            df = pd.DataFrame(
                [dict(x) for x in filas]
            )

            mostrar = df[[
                "codigo",
                "fecha",
                "tipo",
                "area",
                "ubicacion",
                "inspector",
                "estado",
                "total_hallazgos",
                "hallazgos_pendientes"
            ]].copy()

            mostrar.columns = [

                "Código",
                "Fecha",
                "Tipo",
                "Área",
                "Ubicación",
                "Inspector",
                "Estado",
                "Hallazgos",
                "Pendientes"

            ]

            st.dataframe(

                mostrar,

                use_container_width=True,

                hide_index=True

            )

            opciones = {

                (
                    f"{x['codigo']} | "
                    f"{x['tipo']} | "
                    f"{x['area']}"
                ): int(x["id"])

                for x in filas

            }

            seleccionado = st.selectbox(

                "Selecciona una inspección para ver el detalle",

                list(opciones),

                key="detalle_inspeccion_select"

            )

            if st.button(
                "🔎 Ver detalle",
                key="btn_ver_detalle_inspeccion"
            ):

                st.session_state[
                    "inspeccion_seleccionada"
                ] = opciones[seleccionado]

            if (
                st.session_state.get("inspeccion_seleccionada")
                in [int(x["id"]) for x in filas]
            ):

                _render_detalle(

                    int(
                        st.session_state[
                            "inspeccion_seleccionada"
                        ]
                    ),

                    puede_editar

                )

        else:

            st.info(
                "No hay inspecciones que coincidan con los filtros."
            )

    # ========================================================
    # SEGUIMIENTO DE HALLAZGOS
    # ========================================================

    with tab_seguimiento:

        st.subheader("Hallazgos pendientes")

        pendientes_lista = []

        for ins in listar_inspecciones():

            _, _, hs, _ = obtener_inspeccion(
                int(ins["id"])
            )

            for h in hs:

                if h["estado"] != "Cerrado":

                    pendientes_lista.append({

                        "ID": h["id"],

                        "Inspección": ins["codigo"],

                        "Fecha": ins["fecha"],

                        "Área": ins["area"],

                        "Hallazgo": h["descripcion"],

                        "Severidad": h["severidad"],

                        "Responsable": h["responsable"],

                        "Compromiso": h["fecha_compromiso"],

                        "Estado": h["estado"]

                    })

        if pendientes_lista:

            st.dataframe(

                pd.DataFrame(pendientes_lista),

                use_container_width=True,

                hide_index=True

            )

        else:

            st.success(
                "No hay hallazgos pendientes registrados."
            )


# ============================================================
# DETALLE DE INSPECCIÓN
# ============================================================

def _render_detalle(
    inspeccion_id,
    puede_editar
):

    inspeccion, items, hallazgos, evidencias = (
        obtener_inspeccion(inspeccion_id)
    )

    if not inspeccion:
        return

    st.divider()

    st.subheader(
        f"Detalle: {inspeccion['codigo']}"
    )

    a, b, c = st.columns(3)

    a.write(
        f"**Tipo:** {inspeccion['tipo']}"
    )

    b.write(
        f"**Fecha:** {inspeccion['fecha']}"
    )

    c.write(
        f"**Área:** {inspeccion['area']}"
    )

    st.write(
        f"**Inspector:** {inspeccion['inspector']} "
        f"· **Ubicación:** "
        f"{inspeccion['ubicacion'] or 'No especificada'}"
    )

    st.write(
        f"**Observaciones:** "
        f"{inspeccion['observaciones'] or 'Sin observaciones'}"
    )

    # --------------------------------------------------------
    # RESULTADOS DE LA INSPECCIÓN
    # --------------------------------------------------------

    st.markdown(
        "#### Resultados de la lista de verificación"
    )

    st.dataframe(

        pd.DataFrame([

            {
                "Criterio": x["criterio"],

                "Resultado": x["resultado"],

                "Observación": x["observacion"]
            }

            for x in items

        ]),

        use_container_width=True,

        hide_index=True

    )

    # --------------------------------------------------------
    # FOTOGRAFÍAS
    # --------------------------------------------------------

    st.markdown(
        "#### Evidencias fotográficas"
    )

    if evidencias:

        cols = st.columns(3)

        for idx, ev in enumerate(evidencias):

            with cols[idx % 3]:

                st.image(

                    bytes(ev["contenido"]),

                    caption=ev["nombre_archivo"],

                    use_container_width=True

                )

    else:

        st.caption(
            "Esta inspección no tiene fotografías adjuntas."
        )

    # --------------------------------------------------------
    # HALLAZGOS Y ACCIONES CORRECTIVAS
    # --------------------------------------------------------

    st.markdown(
        "#### Hallazgos y acciones correctivas"
    )

    if hallazgos:

        for h in hallazgos:

            with st.expander(

                f"Hallazgo #{h['id']} · "
                f"{h['severidad']} · "
                f"{h['estado']}",

                expanded=h["estado"] != "Cerrado"

            ):

                st.write(
                    h["descripcion"]
                )

                if puede_editar:

                    with st.form(
                        f"form_hallazgo_{h['id']}"
                    ):

                        estado = st.selectbox(

                            "Estado",

                            [
                                "Abierto",
                                "En proceso",
                                "Cerrado"
                            ],

                            index=(
                                ["Abierto", "En proceso", "Cerrado"]
                                .index(h["estado"])
                                if h["estado"] in [
                                    "Abierto",
                                    "En proceso",
                                    "Cerrado"
                                ]
                                else 0
                            )

                        )

                        responsable = st.text_input(

                            "Responsable",

                            value=h["responsable"] or ""

                        )

                        fecha = st.date_input(

                            "Fecha compromiso",

                            value=(
                                h["fecha_compromiso"]
                                or date.today()
                            )

                        )

                        accion = st.text_area(

                            "Acción correctiva / evidencia de cierre",

                            value=h["accion_correctiva"] or ""

                        )

                        if st.form_submit_button(
                            "Guardar seguimiento"
                        ):

                            actualizar_hallazgo(

                                int(h["id"]),

                                estado,

                                responsable,

                                fecha,

                                accion

                            )

                            st.success(
                                "Seguimiento actualizado."
                            )

                            st.rerun()

                else:

                    st.write(

                        f"Responsable: "
                        f"{h['responsable'] or 'Sin asignar'} "
                        f"· Compromiso: "
                        f"{h['fecha_compromiso'] or 'Sin fecha'} "
                        f"· Acción: "
                        f"{h['accion_correctiva'] or 'Pendiente'}"

                    )

    else:

        st.success(
            "No se generaron hallazgos a partir "
            "de la lista de verificación."
        )

    # --------------------------------------------------------
    # AGREGAR HALLAZGO
    # --------------------------------------------------------

    if puede_editar:

        with st.expander(
            "➕ Agregar hallazgo adicional"
        ):

            with st.form(
                f"nuevo_hallazgo_{inspeccion_id}"
            ):

                desc = st.text_area(
                    "Descripción del hallazgo *"
                )

                tipo = st.selectbox(

                    "Tipo",

                    [
                        "Condición insegura",
                        "Acto inseguro",
                        "Desviación",
                        "Otro"
                    ]

                )

                sev = st.selectbox(

                    "Severidad",

                    [
                        "Baja",
                        "Media",
                        "Alta",
                        "Crítica"
                    ]

                )

                resp = st.text_input(
                    "Responsable"
                )

                fecha = st.date_input(

                    "Fecha compromiso",

                    value=date.today() + timedelta(days=7)

                )

                if st.form_submit_button(
                    "Registrar hallazgo"
                ):

                    if desc.strip():

                        agregar_hallazgo(

                            inspeccion_id,

                            desc.strip(),

                            tipo,

                            sev,

                            resp.strip(),

                            fecha

                        )

                        st.success(
                            "Hallazgo agregado."
                        )

                        st.rerun()

                    else:

                        st.error(
                            "Escribe la descripción del hallazgo."
                        )

        # ----------------------------------------------------
        # AGREGAR FOTOGRAFÍA
        # ----------------------------------------------------

        with st.expander(
            "📷 Agregar evidencia fotográfica"
        ):

            foto = st.file_uploader(

                "Selecciona una imagen",

                type=[
                    "jpg",
                    "jpeg",
                    "png",
                    "webp"
                ],

                key=f"foto_extra_{inspeccion_id}"

            )

            desc_foto = st.text_input(

                "Descripción de la evidencia",

                key=f"desc_foto_{inspeccion_id}"

            )

            if st.button(

                "Guardar fotografía",

                key=f"guardar_foto_{inspeccion_id}"

            ):

                if foto:

                    agregar_evidencia(

                        inspeccion_id,

                        None,

                        {
                            "nombre": foto.name,

                            "mime": foto.type or "image/jpeg",

                            "contenido": foto.getvalue(),

                            "descripcion": desc_foto
                        }

                    )

                    st.success(
                        "Evidencia guardada."
                    )

                    st.rerun()

                else:

                    st.warning(
                        "Selecciona una fotografía."
                    )

        # ----------------------------------------------------
        # ESTADO GENERAL
        # ----------------------------------------------------

        nuevo_estado = st.selectbox(

            "Estado general de la inspección",

            [
                "Abierta",
                "En seguimiento",
                "Cerrada"
            ],

            index=(
                [
                    "Abierta",
                    "En seguimiento",
                    "Cerrada"
                ].index(inspeccion["estado"])
                if inspeccion["estado"] in [
                    "Abierta",
                    "En seguimiento",
                    "Cerrada"
                ]
                else 0
            ),

            key=f"estado_inspeccion_{inspeccion_id}"

        )

        if st.button(

            "Actualizar estado de inspección",

            key=f"actualizar_estado_ins_{inspeccion_id}"

        ):

            actualizar_estado_inspeccion(

                inspeccion_id,

                nuevo_estado

            )

            st.success(
                "Estado actualizado."
            )

            st.rerun()

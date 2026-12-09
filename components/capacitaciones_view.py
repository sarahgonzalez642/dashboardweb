import mimetypes
from datetime import date, datetime, time
from io import BytesIO

import pandas as pd
import qrcode
import streamlit as st

from utils.data_loader import (
    cargar_capacitaciones,
    guardar_capacitacion,
    cargar_empleados,
    cargar_asistencias,
)

from utils.notificaciones import enviar_notificacion_capacitacion

from utils.capacitaciones_core import (
    BASE_URL,
    ESTADO_PENDIENTE,
    ESTADO_PROGRAMADA,
    asegurar_columnas,
    descartar_pendiente,
    guardar_material,
    programar_capacitacion,
    ruta_material,
)


# ============================================================
# NOTIFICACIONES
# ============================================================

def _notificar(df_empleados, nombres, cap, ruta_mat):
    """
    Envía la notificación por correo a los empleados seleccionados.
    """

    if (
        not df_empleados.empty
        and "correo" in df_empleados.columns
    ):
        df_dest = df_empleados[
            df_empleados["nombre"].isin(nombres)
        ]
    else:
        df_dest = pd.DataFrame(
            columns=["nombre", "correo"]
        )

    with st.spinner(
        "Enviando notificaciones por correo..."
    ):

        resultado = enviar_notificacion_capacitacion(
            df_dest,
            cap,
            ruta_mat
        )

    if resultado["error_general"]:

        st.warning(
            "⚠️ La capacitación se guardó, "
            f"pero no se enviaron correos: "
            f"{resultado['error_general']}"
        )

    else:

        if resultado["enviados"]:

            st.success(
                "📧 Correo enviado a: "
                + ", ".join(resultado["enviados"])
            )

        if resultado["sin_correo"]:

            st.warning(
                "⚠️ Sin correo válido registrado: "
                + ", ".join(resultado["sin_correo"])
            )

        for nombre, error in resultado["fallidos"]:

            st.warning(
                f"⚠️ No se pudo enviar a {nombre}: {error}"
            )


# ============================================================
# CAPACITACIONES PENDIENTES GENERADAS POR EL AGENTE
# ============================================================

def _render_pendientes(
    df_caps,
    df_empleados,
    lista_nombres
):
    """
    Muestra las capacitaciones generadas por el agente
    que todavía NO tienen fecha ni asistentes.

    IMPORTANTE:
    Estas capacitaciones NO se programan automáticamente.

    Solo se programan cuando el usuario:
        1. selecciona empleados,
        2. selecciona fecha,
        3. selecciona hora,
        4. presiona "Programar capacitación".
    """

    if (
        df_caps.empty
        or "estado" not in df_caps.columns
    ):
        return

    pendientes = df_caps[
        df_caps["estado"].astype(str)
        == ESTADO_PENDIENTE
    ].copy()

    if pendientes.empty:
        return

    st.subheader(
        "🤖 Sugeridas por el agente · pendientes de programar"
    )

    st.caption(
        "La presentación ya fue generada por el agente. "
        "La fecha, hora y empleados deben ser definidos manualmente "
        "antes de registrar la capacitación."
    )

    # ========================================================
    # RECORRER CADA CAPACITACIÓN PENDIENTE
    # ========================================================

    for _, row in pendientes.iterrows():

        cap_id = int(row["id"])

        nombre_capacitacion = str(
            row.get("nombre", "")
        ).strip()

        with st.expander(
            f"🆕 {nombre_capacitacion} · Capacitación #{cap_id}"
        ):

            origen = row.get(
                "origen_riesgo"
            )

            if (
                isinstance(origen, str)
                and origen.strip()
            ):
                st.caption(
                    f"Origen: {origen}"
                )

            # ------------------------------------------------
            # PRESENTACIÓN GENERADA POR EL AGENTE
            # ------------------------------------------------

            ruta_mat = ruta_material(
                row.get("material_ruta")
            )

            nombre_mat = row.get(
                "material_nombre",
                "presentacion.pptx"
            )

            if ruta_mat:

                with open(
                    ruta_mat,
                    "rb"
                ) as f_mat:

                    st.download_button(
                        "📥 Descargar presentación (.pptx)",
                        data=f_mat.read(),
                        file_name=str(nombre_mat),
                        mime=(
                            mimetypes.guess_type(
                                str(nombre_mat)
                            )[0]
                            or "application/octet-stream"
                        ),
                        key=f"dl_pend_{cap_id}",
                    )

            # =================================================
            # FORMULARIO DE PROGRAMACIÓN MANUAL
            # =================================================

            with st.form(
                key=f"form_prog_{cap_id}"
            ):

                st.markdown(
                    "### 📅 Programación manual"
                )

                st.info(
                    "⚠️ Esta capacitación permanecerá pendiente "
                    "hasta que definas manualmente la fecha, hora "
                    "y empleados y presiones el botón "
                    "«Programar capacitación»."
                )

                # ------------------------------------------------
                # EMPLEADOS
                # ------------------------------------------------

                asistentes = st.multiselect(
                    "👥 Empleados a quienes aplica",
                    options=lista_nombres,
                    default=[],
                    key=f"emp_pend_{cap_id}",
                    help=(
                        "Selecciona uno o varios empleados "
                        "que deben asistir."
                    ),
                )

                st.markdown(
                    "#### Fecha y hora"
                )

                col1, col2 = st.columns(2)

                with col1:

                    fecha_inicio = st.date_input(
                        "📅 Fecha de inicio",
                        value=None,
                        key=f"fi_pend_{cap_id}",
                    )

                    hora_inicio = st.time_input(
                        "🕐 Hora de inicio",
                        value=None,
                        key=f"hi_pend_{cap_id}",
                    )

                with col2:

                    fecha_fin = st.date_input(
                        "📅 Fecha de finalización",
                        value=None,
                        key=f"ff_pend_{cap_id}",
                    )

                    hora_fin = st.time_input(
                        "🕐 Hora de finalización",
                        value=None,
                        key=f"hf_pend_{cap_id}",
                    )

                # ------------------------------------------------
                # NOTIFICACIÓN
                # ------------------------------------------------

                enviar = st.checkbox(
                    "📧 Notificar por correo a los empleados citados",
                    value=True,
                    key=f"mail_pend_{cap_id}",
                )

                st.markdown("---")

                col_btn1, col_btn2 = st.columns(2)

                programar = col_btn1.form_submit_button(
                    "✅ Programar capacitación",
                    type="primary",
                )

                descartar = col_btn2.form_submit_button(
                    "🗑️ Descartar",
                )

            # =================================================
            # DESCARTAR
            # =================================================

            if descartar:

                try:

                    descartar_pendiente(
                        cap_id
                    )

                    st.session_state[
                        "flash_caps"
                    ] = (
                        f"🗑️ «{nombre_capacitacion}» "
                        "fue descartada."
                    )

                    st.rerun()

                except Exception as error:

                    st.error(
                        "No se pudo descartar la capacitación: "
                        f"{error}"
                    )

                # IMPORTANTE:
                # después de descartar no debemos continuar
                # con ninguna otra acción.
                continue

            # =================================================
            # PROGRAMAR
            # =================================================

            if not programar:

                # MUY IMPORTANTE:
                # si el usuario NO presionó el botón,
                # no hacemos absolutamente nada.
                continue

            # =================================================
            # VALIDACIÓN DE EMPLEADOS
            # =================================================

            if not asistentes:

                st.error(
                    "❌ Debes seleccionar al menos un empleado."
                )

                continue

            # =================================================
            # VALIDACIÓN DE FECHAS
            # =================================================

            if fecha_inicio is None:

                st.error(
                    "❌ Debes seleccionar la fecha de inicio."
                )

                continue

            if fecha_fin is None:

                st.error(
                    "❌ Debes seleccionar la fecha de finalización."
                )

                continue

            # =================================================
            # VALIDACIÓN DE HORAS
            # =================================================

            if hora_inicio is None:

                st.error(
                    "❌ Debes seleccionar la hora de inicio."
                )

                continue

            if hora_fin is None:

                st.error(
                    "❌ Debes seleccionar la hora de finalización."
                )

                continue

            # =================================================
            # VALIDACIÓN FECHA/HORA COMPLETA
            # =================================================

            inicio = datetime.combine(
                fecha_inicio,
                hora_inicio
            )

            fin = datetime.combine(
                fecha_fin,
                hora_fin
            )

            if fin <= inicio:

                st.error(
                    "❌ La fecha y hora de finalización "
                    "deben ser posteriores a la fecha y hora "
                    "de inicio."
                )

                continue

            # =================================================
            # PROGRAMACIÓN REAL
            # =================================================

            try:

                with st.spinner(
                    "Registrando capacitación..."
                ):

                    cap = programar_capacitacion(
                        cap_id=cap_id,
                        empleados=asistentes,
                        fecha_inicio=fecha_inicio,
                        hora_inicio=hora_inicio,
                        fecha_fin=fecha_fin,
                        hora_fin=hora_fin,
                    )

                fila_plan = cap.get(
                    "fila_plan_anual"
                )

                # ------------------------------------------------
                # MENSAJES DE CONFIRMACIÓN
                # ------------------------------------------------

                st.success(
                    "✅ ¡Capacitación programada correctamente!"
                )

                st.success(
                    f"📅 Fecha: "
                    f"{fecha_inicio.strftime('%d/%m/%Y')} "
                    f"de {hora_inicio.strftime('%H:%M')} "
                    f"a {hora_fin.strftime('%H:%M')}"
                )

                st.success(
                    f"👥 Asistentes: "
                    f"{len(asistentes)} empleado(s)"
                )

                st.success(
                    "📋 También quedó registrada automáticamente "
                    f"en el Plan Anual de Trabajo {fecha_inicio.year} "
                     f"(fila {fila_plan})."
                )

                # ------------------------------------------------
                # NOTIFICACIÓN
                # ------------------------------------------------

                if enviar:

                    _notificar(
                        df_empleados,
                        asistentes,
                        cap,
                        ruta_mat
                    )

                st.session_state[
                    "flash_caps"
                ] = (
                    f"✅ «{nombre_capacitacion}» "
                    f"fue programada para "
                    f"{fecha_inicio.strftime('%d/%m/%Y')} "
                    f"a las "
                    f"{hora_inicio.strftime('%H:%M')}. "
                    "También fue registrada "
                    "en el Plan Anual de Trabajo."
                )

                st.rerun()

            except Exception as error:

                st.error(
                    "❌ No se pudo completar la programación: "
                    f"{error}"
                )


# ============================================================
# MÓDULO PRINCIPAL
# ============================================================

def render_capacitaciones(
    volver_dashboard_callback
):

    # ========================================================
    # BOTÓN VOLVER
    # ========================================================

    if st.button(
        "⬅️ Volver al Dashboard General",
        on_click=volver_dashboard_callback
    ):
        pass

    # ========================================================
    # ENCABEZADO
    # ========================================================

    col_l1, col_l2 = st.columns(
        [1.2, 6]
    )

    with col_l1:

        try:

            st.image(
                "logo.png",
                width=140
            )

        except Exception:
            pass

    with col_l2:

        st.markdown(
            """
            <h4 style='color: #FFC107; margin-bottom: 0;'>
            INGENIERÍA Y SUMINISTROS J&M S.A.S.
            </h4>
            """,
            unsafe_allow_html=True
        )

        st.title(
            "🎓 Módulo de Capacitaciones"
        )

    # ========================================================
    # MENSAJE DESPUÉS DE PROGRAMAR
    # ========================================================

    mensaje = st.session_state.pop(
        "flash_caps",
        None
    )

    if mensaje:
        st.success(mensaje)

    # ========================================================
    # ASEGURAR ESTRUCTURA BD
    # ========================================================

    asegurar_columnas()

    # ========================================================
    # USUARIO ACTUAL
    # ========================================================

    usuario = (
        st.session_state.get(
            "usuario_actual",
            {}
        )
        or {}
    )

    rol = usuario.get(
        "rol",
        ""
    )

    nombre_usuario = usuario.get(
        "nombre",
        ""
    )

    # ========================================================
    # CARGAR EMPLEADOS
    # ========================================================

    df_empleados = cargar_empleados()

    if (
        not df_empleados.empty
        and "nombre" in df_empleados.columns
    ):

        lista_nombres_empleados = (
            df_empleados["nombre"]
            .dropna()
            .astype(str)
            .tolist()
        )

    else:

        lista_nombres_empleados = [
            "Administrador Principal"
        ]

    # ========================================================
    # CREACIÓN MANUAL
    # ========================================================

    if rol in [
        "Super Admin",
        "Admin"
    ]:

        with st.form(
            "form_capacitacion",
            clear_on_submit=True
        ):

            st.subheader(
                "➕ Registrar Nueva Capacitación"
            )

            nombre_cap = st.text_input(
                "Nombre de la Capacitación"
            )

            empleados_seleccionados = st.multiselect(
                "Empleados Asistentes "
                "(Selecciona de la lista)",
                options=lista_nombres_empleados
            )

            col_f1, col_f2 = st.columns(2)

            with col_f1:

                fecha_inicio = st.date_input(
                    "Fecha de Inicio"
                )

                hora_inicio = st.time_input(
                    "Hora de Inicio"
                )

            with col_f2:

                fecha_fin = st.date_input(
                    "Fecha de Fin"
                )

                hora_fin = st.time_input(
                    "Hora de Fin"
                )

            material_archivo = st.file_uploader(
                "Subir Material "
                "(PDF, PPTX, Word, MP4)",
                type=[
                    "pdf",
                    "pptx",
                    "docx",
                    "mp4"
                ]
            )

            enviar_correo = st.checkbox(
                "📧 Notificar por correo "
                "a los empleados citados",
                value=True
            )

            btn_crear = st.form_submit_button(
                "🚀 Crear Capacitación "
                "y Generar Enlace Automático",
                type="primary"
            )

            if btn_crear:

                if (
                    nombre_cap
                    and empleados_seleccionados
                ):

                    if (
                        datetime.combine(
                            fecha_fin,
                            hora_fin
                        )
                        <=
                        datetime.combine(
                            fecha_inicio,
                            hora_inicio
                        )
                    ):

                        st.error(
                            "La fecha y hora de finalización "
                            "deben ser posteriores al inicio."
                        )

                    else:

                        lista_caps = (
                            cargar_capacitaciones()
                        )

                        if (
                            not lista_caps.empty
                            and "id" in lista_caps.columns
                        ):

                            id_nuevo = (
                                int(
                                    lista_caps["id"].max()
                                )
                                + 1
                            )

                        else:

                            id_nuevo = 1

                        link_automatico = (
                            f"{BASE_URL}/"
                            f"?view=asistencia"
                            f"&id={id_nuevo}"
                        )

                        nombre_archivo = (
                            material_archivo.name
                            if material_archivo
                            else "Sin archivo"
                        )

                        material_guardado = ""

                        if material_archivo:

                            material_guardado = (
                                guardar_material(
                                    material_archivo.name,
                                    material_archivo.getvalue(),
                                    id_nuevo
                                )
                            )

                        nueva_cap = {

                            "id": id_nuevo,

                            "nombre": nombre_cap,

                            "empleados":
                                ", ".join(
                                    empleados_seleccionados
                                ),

                            "fecha_inicio":
                                str(fecha_inicio),

                            "hora_inicio":
                                str(hora_inicio),

                            "fecha_fin":
                                str(fecha_fin),

                            "hora_fin":
                                str(hora_fin),

                            "link_asistencia":
                                link_automatico,

                            "material_nombre":
                                nombre_archivo,

                            "material_ruta":
                                material_guardado,

                            "estado":
                                ESTADO_PROGRAMADA,
                        }

                        guardar_capacitacion(
                            nueva_cap
                        )

                        st.success(
                            "¡Capacitación creada "
                            "con éxito y enlace "
                            "automático generado!"
                        )

                        if enviar_correo:

                            _notificar(
                                df_empleados,
                                empleados_seleccionados,
                                nueva_cap,
                                ruta_material(
                                    material_guardado
                                )
                            )

                else:

                    st.error(
                        "Completa el nombre y "
                        "selecciona al menos "
                        "un empleado asistente."
                    )

    # ========================================================
    # CARGAR CAPACITACIONES
    # ========================================================

    st.markdown("---")

    df_caps = cargar_capacitaciones()

    # ========================================================
    # PENDIENTES DEL AGENTE
    # ========================================================

    if rol in [
        "Super Admin",
        "Admin"
    ]:

        _render_pendientes(
            df_caps,
            df_empleados,
            lista_nombres_empleados
        )

    # ========================================================
    # LISTADO DE CAPACITACIONES PROGRAMADAS
    # ========================================================

    st.subheader(
        "📋 Listado de Capacitaciones Asignadas"
    )

    if (
        not df_caps.empty
        and "estado" in df_caps.columns
    ):

        df_caps = df_caps[
            df_caps["estado"].astype(str)
            != ESTADO_PENDIENTE
        ]

    if not df_caps.empty:

        # ----------------------------------------------------
        # EMPLEADO NORMAL
        # ----------------------------------------------------

        if rol == "Usuario / Empleado":

            df_caps = df_caps[
                df_caps["empleados"]
                .astype(str)
                .str.contains(
                    nombre_usuario,
                    na=False,
                    regex=False
                )
            ]

        if df_caps.empty:

            st.info(
                "No tienes capacitaciones "
                "asignadas en este momento."
            )

        else:

            df_asis_todas = (
                cargar_asistencias()
            )

            # =================================================
            # RECORRER CAPACITACIONES
            # =================================================

            for index, row in df_caps.iterrows():

                h_ini = row.get(
                    "hora_inicio",
                    "08:00"
                )

                h_fin = row.get(
                    "hora_fin",
                    "18:00"
                )

                total_citados_row = len(
                    [
                        e
                        for e in str(
                            row["empleados"]
                        ).split(",")
                        if e.strip()
                    ]
                )

                asistieron_n = 0

                if not df_asis_todas.empty:

                    reg_prev = (
                        df_asis_todas[
                            (
                                df_asis_todas[
                                    "capacitacion_id"
                                ]
                                == row["id"]
                            )
                            &
                            (
                                df_asis_todas[
                                    "asistio"
                                ]
                                == True
                            )
                        ]
                    )

                    asistieron_n = len(
                        reg_prev
                    )

                if total_citados_row:

                    badge_estado = (
                        f"🟢 "
                        f"{asistieron_n}/"
                        f"{total_citados_row} "
                        "asistieron"
                    )

                else:

                    badge_estado = (
                        "Sin citados"
                    )

                # =================================================
                # EXPANDER
                # =================================================

                with st.expander(
                    f"📌 {row['nombre']} · "
                    f"{row['fecha_inicio']} "
                    f"({h_ini}) → "
                    f"{row['fecha_fin']} "
                    f"({h_fin}) · "
                    f"{badge_estado}"
                ):

                    st.write(
                        "**Personal Citado:** "
                        f"{row['empleados']}"
                    )

                    st.write(
                        "**Enlace Automático de "
                        f"Asistencia:** "
                        f"[{row['link_asistencia']}]"
                        f"({row['link_asistencia']})"
                    )

                    # ------------------------------------------------
                    # MATERIAL
                    # ------------------------------------------------

                    nombre_material = (
                        row.get(
                            "material_nombre",
                            "Sin archivo"
                        )
                    )

                    if (
                        not isinstance(
                            nombre_material,
                            str
                        )
                        or
                        not nombre_material.strip()
                    ):

                        nombre_material = (
                            "Sin archivo"
                        )

                    st.write(
                        "**Material adjunto:** "
                        f"{nombre_material}"
                    )

                    ruta_mat = (
                        ruta_material(
                            row.get(
                                "material_ruta"
                            )
                        )
                    )

                    if ruta_mat:

                        with open(
                            ruta_mat,
                            "rb"
                        ) as f_mat:

                            datos_mat = (
                                f_mat.read()
                            )

                        st.download_button(
                            label=(
                                "📥 Descargar material"
                            ),
                            data=datos_mat,
                            file_name=(
                                nombre_material
                            ),
                            mime=(
                                mimetypes.guess_type(
                                    nombre_material
                                )[0]
                                or
                                "application/octet-stream"
                            ),
                            key=(
                                f"dl_material_"
                                f"{row['id']}"
                            )
                        )

                    elif (
                        nombre_material
                        != "Sin archivo"
                    ):

                        st.caption(
                            "⚠️ El archivo de esta "
                            "capacitación no quedó guardado. "
                            "Vuelve a crearla adjuntando "
                            "el archivo."
                        )

                    # =================================================
                    # QR
                    # =================================================

                    qr = qrcode.QRCode(
                        box_size=4,
                        border=2
                    )

                    qr.add_data(
                        row[
                            "link_asistencia"
                        ]
                    )

                    qr.make(
                        fit=True
                    )

                    img = qr.make_image(
                        fill_color="black",
                        back_color="white"
                    )

                    buf = BytesIO()

                    img.save(
                        buf
                    )

                    buf.seek(0)

                    st.image(
                        buf,
                        caption=(
                            "Código QR de "
                            "Registro de Asistencia"
                        ),
                        width=150
                    )

                    # =================================================
                    # PANEL DE ASISTENCIA
                    # =================================================

                    if rol in [
                        "Super Admin",
                        "Admin"
                    ]:

                        st.markdown(
                            """
                            <style>
                                .jm-pill {
                                    display:inline-block;
                                    padding:4px 12px;
                                    border-radius:999px;
                                    font-size:0.82rem;
                                    font-weight:600;
                                    margin:3px 4px 3px 0;
                                }

                                .jm-pill-ok {
                                    background:rgba(76,175,80,0.15);
                                    color:#81C784;
                                    border:1px solid #4CAF50;
                                }

                                .jm-pill-bad {
                                    background:rgba(244,67,54,0.15);
                                    color:#E57373;
                                    border:1px solid #F44336;
                                }

                                .jm-pill-wait {
                                    background:rgba(158,158,158,0.15);
                                    color:#BDBDBD;
                                    border:1px solid #757575;
                                }
                            </style>
                            """,
                            unsafe_allow_html=True
                        )

                        st.markdown("---")

                        st.markdown(
                            "##### 📊 Estado de "
                            "Asistencia del "
                            "Personal Citado"
                        )

                        empleados_citados_row = [
                            e.strip()
                            for e in str(
                                row["empleados"]
                            ).split(",")
                            if e.strip()
                        ]

                        if (
                            not df_asis_todas.empty
                        ):

                            registros_cap = (
                                df_asis_todas[
                                    df_asis_todas[
                                        "capacitacion_id"
                                    ]
                                    == row["id"]
                                ]
                            )

                        else:

                            registros_cap = (
                                pd.DataFrame()
                            )

                        asistieron = []
                        no_asistieron = []
                        pendientes = []

                        for emp in (
                            empleados_citados_row
                        ):

                            if (
                                not registros_cap.empty
                                and
                                emp in
                                registros_cap[
                                    "empleado_nombre"
                                ].values
                            ):

                                reg_emp = (
                                    registros_cap[
                                        registros_cap[
                                            "empleado_nombre"
                                        ]
                                        == emp
                                    ]
                                    .iloc[0]
                                )

                                if bool(
                                    reg_emp[
                                        "asistio"
                                    ]
                                ):

                                    asistieron.append(
                                        emp
                                    )

                                else:

                                    no_asistieron.append(
                                        emp
                                    )

                            else:

                                pendientes.append(
                                    emp
                                )

                        total_citados = len(
                            empleados_citados_row
                        )

                        porcentaje = (
                            int(
                                (
                                    len(asistieron)
                                    /
                                    total_citados
                                )
                                * 100
                            )
                            if total_citados
                            else 0
                        )

                        col_m1, col_m2, col_m3, col_m4 = (
                            st.columns(4)
                        )

                        col_m1.metric(
                            "👥 Citados",
                            total_citados
                        )

                        col_m2.metric(
                            "✅ Asistieron",
                            len(asistieron)
                        )

                        col_m3.metric(
                            "❌ No asistieron",
                            len(no_asistieron)
                        )

                        col_m4.metric(
                            "⏳ Pendientes",
                            len(pendientes)
                        )

                        st.progress(
                            porcentaje / 100,
                            text=(
                                f"📈 {porcentaje}% "
                                "de asistencia confirmada"
                            )
                        )

                        st.write("")

                        col_r1, col_r2, col_r3 = (
                            st.columns(3)
                        )

                        with col_r1:

                            st.markdown(
                                "**✅ Asistieron**"
                            )

                            if asistieron:

                                st.markdown(
                                    "".join(
                                        f"""
                                        <span class='jm-pill jm-pill-ok'>
                                            {e}
                                        </span>
                                        """
                                        for e in asistieron
                                    ),
                                    unsafe_allow_html=True
                                )

                            else:

                                st.caption(
                                    "Nadie registrado aún."
                                )

                        with col_r2:

                            st.markdown(
                                "**❌ No asistieron**"
                            )

                            if no_asistieron:

                                st.markdown(
                                    "".join(
                                        f"""
                                        <span class='jm-pill jm-pill-bad'>
                                            {e}
                                        </span>
                                        """
                                        for e in no_asistieron
                                    ),
                                    unsafe_allow_html=True
                                )

                            else:

                                st.caption(
                                    "Nadie registrado aún."
                                )

                        with col_r3:

                            st.markdown(
                                "**⏳ Sin registrar**"
                            )

                            if pendientes:

                                st.markdown(
                                    "".join(
                                        f"""
                                        <span class='jm-pill jm-pill-wait'>
                                            {e}
                                        </span>
                                        """
                                        for e in pendientes
                                    ),
                                    unsafe_allow_html=True
                                )

                            else:

                                st.caption(
                                    "¡Todos ya registraron!"
                                )

                    # =================================================
                    # EVIDENCIA
                    # =================================================

                    st.markdown("---")

                    st.markdown(
                        "##### 📤 Subir Evidencia "
                        "de Asistencia"
                    )

                    st.markdown(
                        "Adjunta tu soporte de participación "
                        "(Formatos permitidos: "
                        "`.png`, `.jpg`, `.pdf`, `.docx`)."
                    )

                    with st.form(
                        key=f"form_evidencia_{row['id']}"
                    ):

                        evidencia_file = (
                            st.file_uploader(
                                "Seleccionar archivo "
                                "de evidencia",
                                type=[
                                    "png",
                                    "jpg",
                                    "jpeg",
                                    "pdf",
                                    "docx"
                                ],
                                key=(
                                    f"file_ev_"
                                    f"{row['id']}"
                                )
                            )
                        )

                        btn_subir_ev = (
                            st.form_submit_button(
                                "💾 Guardar Evidencia",
                                type="primary"
                            )
                        )

                        if btn_subir_ev:

                            if (
                                evidencia_file
                                is not None
                            ):

                                st.success(
                                    f"¡Evidencia "
                                    f"'{evidencia_file.name}' "
                                    "cargada y guardada "
                                    "exitosamente para "
                                    f"la capacitación "
                                    f"'{row['nombre']}'!"
                                )

                            else:

                                st.error(
                                    "Por favor selecciona "
                                    "un archivo antes de guardar."
                                )

    else:

        st.info(
            "No hay capacitaciones "
            "registradas en el sistema."
        )
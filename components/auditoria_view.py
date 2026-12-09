
import json
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from database.auditoria_db import (
    obtener_sesiones,
    obtener_cambios,
    obtener_tablas_auditables,
    revertir_cambio,
)


def _es_superadmin(usuario):

    return (
        str(usuario.get("username", "")).lower() == "superadmin"
        and usuario.get("rol") == "Super Admin"
    )


def _duracion(segundos):

    if segundos is None:
        return "No disponible"

    segundos = max(0, int(segundos))

    horas, resto = divmod(segundos, 3600)
    minutos, segundos = divmod(resto, 60)

    return f"{horas} h {minutos} min {segundos} s"


def _json_seguro(valor):

    if valor is None:
        return "{}"

    if isinstance(valor, str):

        try:
            valor = json.loads(valor)
        except Exception:
            return valor

    if not isinstance(valor, dict):
        return json.dumps(valor, ensure_ascii=False, indent=2, default=str)

    # No exponer hashes ni credenciales.
    datos = {}

    for clave, contenido in valor.items():

        if any(
            palabra in str(clave).lower()
            for palabra in [
                "password",
                "contraseña",
                "secret",
                "token"
            ]
        ):
            datos[clave] = "[DATO PROTEGIDO]"
        else:
            datos[clave] = contenido

    return json.dumps(
        datos,
        ensure_ascii=False,
        indent=2,
        default=str
    )


def render_auditoria(volver_dashboard_callback):

    usuario = st.session_state.get(
        "usuario_actual",
        {}
    ) or {}

    if not _es_superadmin(usuario):

        st.error(
            "⛔ Este módulo es exclusivo del usuario superadmin."
        )
        return

    st.markdown("""
        <style>

        .audit-banner {
            background: linear-gradient(135deg,#242424,#151515);
            border: 1px solid #444;
            border-left: 5px solid #FFC107;
            padding: 22px;
            border-radius: 12px;
            margin-bottom: 20px;
        }

        .audit-banner h2 {
            color: #FFC107;
            margin: 0;
        }

        .audit-banner p {
            color: #BBB;
            margin-bottom: 0;
        }

        .audit-stat {
            background: #202020;
            border: 1px solid #383838;
            border-radius: 12px;
            padding: 16px;
        }

        .audit-stat .numero {
            font-size: 26px;
            font-weight: bold;
            color: #FFC107;
        }

        .audit-stat .etiqueta {
            color: #AAA;
            font-size: 13px;
        }

        </style>
    """, unsafe_allow_html=True)

    # ========================================================
    # ENCABEZADO
    # ========================================================

    col1, col2 = st.columns([1, 5])

    with col1:

        if st.button("⬅️ Volver", width="stretch"):
            volver_dashboard_callback()
            st.rerun()

    with col2:

        st.markdown("""
            <div class="audit-banner">
                <h2>🔐 AUDITORÍA Y CONTROL DEL SISTEMA</h2>
                <p>
                    Registro de actividad, seguimiento de usuarios,
                    historial de modificaciones y restauración de datos.
                </p>
            </div>
        """, unsafe_allow_html=True)

    # ========================================================
    # FILTROS GENERALES
    # ========================================================

    st.subheader("🔎 Filtros de consulta")

    col1, col2, col3 = st.columns(3)

    with col1:

        fecha_inicio = st.date_input(
            "Desde",
            value=date.today() - timedelta(days=30),
            key="audit_fecha_inicio"
        )

    with col2:

        fecha_fin = st.date_input(
            "Hasta",
            value=date.today(),
            key="audit_fecha_fin"
        )

    with col3:

        if st.button(
            "🔄 Actualizar información",
            width="stretch"
        ):
            st.rerun()

    if fecha_inicio > fecha_fin:

        st.error(
            "La fecha inicial no puede ser posterior a la fecha final."
        )
        return

    # ========================================================
    # CARGAR INFORMACIÓN
    # ========================================================

    sesiones = obtener_sesiones(
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin
    )

    cambios = obtener_cambios(
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin
    )

    df_sesiones = pd.DataFrame([
        dict(fila) for fila in sesiones
    ])

    df_cambios = pd.DataFrame([
        dict(fila) for fila in cambios
    ])

    # ========================================================
    # INDICADORES
    # ========================================================

    total_sesiones = len(df_sesiones)

    sesiones_activas = (
        int(
            (df_sesiones["estado"] == "Activa").sum()
        )
        if not df_sesiones.empty else 0
    )

    total_cambios = len(df_cambios)

    cambios_revertidos = (
        int(df_cambios["revertido"].fillna(False).sum())
        if not df_cambios.empty else 0
    )

    c1, c2, c3, c4 = st.columns(4)

    indicadores = [
        (c1, total_sesiones, "Sesiones registradas"),
        (c2, sesiones_activas, "Sesiones activas"),
        (c3, total_cambios, "Modificaciones registradas"),
        (c4, cambios_revertidos, "Cambios revertidos"),
    ]

    for columna, numero, etiqueta in indicadores:

        with columna:

            st.markdown(
                f"""
                <div class="audit-stat">
                    <div class="numero">{numero}</div>
                    <div class="etiqueta">{etiqueta}</div>
                </div>
                """,
                unsafe_allow_html=True
            )

    st.markdown("---")

    # ========================================================
    # PESTAÑAS
    # ========================================================

    pestañas = st.tabs([
        "👥 Sesiones de usuarios",
        "📝 Historial de cambios",
        "↩️ Revertir modificaciones"
    ])

    # ========================================================
    # PESTAÑA 1: SESIONES
    # ========================================================

    with pestañas[0]:

        st.subheader("👥 Control de ingreso y salida")

        st.write(
            "Consulta quién ingresó, cuándo inició sesión, "
            "cuándo salió y cuánto tiempo permaneció conectado."
        )

        if df_sesiones.empty:

            st.info(
                "No existen sesiones registradas para este periodo."
            )

        else:

            df_mostrar = df_sesiones.copy()

            df_mostrar["duracion"] = (
                df_mostrar["duracion_segundos"]
                .apply(_duracion)
            )

            df_mostrar = df_mostrar.rename(
                columns={
                    "username": "Usuario",
                    "nombre_usuario": "Nombre",
                    "rol": "Rol",
                    "fecha_ingreso": "Fecha y hora de ingreso",
                    "fecha_salida": "Fecha y hora de salida",
                    "ultima_actividad": "Última actividad",
                    "duracion": "Tiempo conectado",
                    "estado": "Estado"
                }
            )

            columnas = [
                "Usuario",
                "Nombre",
                "Rol",
                "Fecha y hora de ingreso",
                "Fecha y hora de salida",
                "Última actividad",
                "Tiempo conectado",
                "Estado"
            ]

            st.dataframe(
                df_mostrar[columnas],
                width="stretch",
                hide_index=True
            )

            st.download_button(
                "📥 Exportar sesiones a CSV",
                data=df_mostrar[columnas].to_csv(
                    index=False
                ).encode("utf-8-sig"),
                file_name="reporte_sesiones.csv",
                mime="text/csv"
            )

            st.caption(
                "Las sesiones cerradas por inactividad utilizan "
                "la última actividad registrada como hora estimada "
                "de finalización. El cierre explícito registra la "
                "hora real de salida."
            )

    # ========================================================
    # PESTAÑA 2: HISTORIAL DE CAMBIOS
    # ========================================================

    with pestañas[1]:

        st.subheader("📝 Historial de modificaciones")

        st.write(
            "Aquí puedes consultar los registros que fueron "
            "insertados, modificados o eliminados por los usuarios."
        )

        usuarios = (
            sorted(
                df_cambios["username"]
                .dropna()
                .astype(str)
                .unique()
                .tolist()
            )
            if not df_cambios.empty else []
        )

        tablas = obtener_tablas_auditables()

        c1, c2, c3 = st.columns(3)

        with c1:

            filtro_usuario = st.selectbox(
                "Empleado o usuario",
                ["Todos"] + usuarios,
                key="audit_usuario"
            )

        with c2:

            filtro_tabla = st.selectbox(
                "Módulo / Tabla",
                ["Todas"] + tablas,
                key="audit_tabla"
            )

        with c3:

            filtro_operacion = st.selectbox(
                "Tipo de operación",
                [
                    "Todas",
                    "INSERT",
                    "UPDATE",
                    "DELETE"
                ],
                key="audit_operacion"
            )

        if not df_cambios.empty:

            df_filtrado = df_cambios.copy()

            if filtro_usuario != "Todos":

                df_filtrado = df_filtrado[
                    df_filtrado["username"] == filtro_usuario
                ]

            if filtro_tabla != "Todas":

                df_filtrado = df_filtrado[
                    df_filtrado["tabla"] == filtro_tabla
                ]

            if filtro_operacion != "Todas":

                df_filtrado = df_filtrado[
                    df_filtrado["operacion"] == filtro_operacion
                ]

            columnas = [
                "id",
                "username",
                "esquema",
                "tabla",
                "operacion",
                "clave_primaria",
                "fecha_cambio",
                "revertido",
                "revertido_por"
            ]

            df_lista = df_filtrado[columnas].copy()

            df_lista = df_lista.rename(
                columns={
                    "id": "ID",
                    "username": "Usuario",
                    "esquema": "Esquema",
                    "tabla": "Tabla",
                    "operacion": "Operación",
                    "clave_primaria": "Registro",
                    "fecha_cambio": "Fecha del cambio",
                    "revertido": "Revertido",
                    "revertido_por": "Revertido por"
                }
            )

            st.dataframe(
                df_lista,
                width="stretch",
                hide_index=True
            )

            opciones = {
                f"#{int(fila['id'])} | "
                f"{fila['username']} | "
                f"{fila['tabla']} | "
                f"{fila['operacion']} | "
                f"{fila['fecha_cambio']}":
                int(fila["id"])

                for _, fila in df_filtrado.iterrows()
            }

            if opciones:

                st.markdown("---")

                seleccionado = st.selectbox(
                    "Selecciona un movimiento para ver sus detalles",
                    list(opciones.keys()),
                    key="audit_detalle"
                )

                cambio_id = opciones[seleccionado]

                detalle = df_filtrado[
                    df_filtrado["id"] == cambio_id
                ].iloc[0]

                col1, col2 = st.columns(2)

                with col1:

                    st.markdown("##### 📤 Datos anteriores")

                    st.code(
                        _json_seguro(
                            detalle["datos_anteriores"]
                        ),
                        language="json"
                    )

                with col2:

                    st.markdown("##### 📥 Datos posteriores")

                    st.code(
                        _json_seguro(
                            detalle["datos_nuevos"]
                        ),
                        language="json"
                    )

        else:

            st.info(
                "No existen modificaciones registradas en este periodo."
            )

    # ========================================================
    # PESTAÑA 3: REVERSIÓN
    # ========================================================

    with pestañas[2]:

        st.subheader("↩️ Restaurar información anterior")

        st.warning(
            "La restauración modifica nuevamente la base de datos. "
            "La reversión también quedará registrada en el historial."
        )

        if df_cambios.empty:

            st.info(
                "No existen cambios disponibles para restaurar."
            )

        else:

            df_disponibles = df_cambios[
                ~df_cambios["revertido"].fillna(False)
            ].copy()

            if df_disponibles.empty:

                st.success(
                    "Todos los movimientos consultados ya fueron revertidos."
                )

            else:

                opciones = {
                    f"#{int(fila['id'])} | "
                    f"{fila['username']} | "
                    f"{fila['tabla']} | "
                    f"{fila['operacion']} | "
                    f"{fila['fecha_cambio']}":
                    int(fila["id"])

                    for _, fila in df_disponibles.iterrows()
                }

                seleccionado = st.selectbox(
                    "Seleccionar modificación que deseas revertir",
                    list(opciones.keys()),
                    key="audit_revertir_id"
                )

                cambio_id = opciones[seleccionado]

                cambio = df_disponibles[
                    df_disponibles["id"] == cambio_id
                ].iloc[0]

                st.markdown("#### Detalles de la operación")

                st.write({
                    "ID": int(cambio["id"]),
                    "Usuario": cambio["username"],
                    "Tabla": cambio["tabla"],
                    "Operación": cambio["operacion"],
                    "Fecha": str(cambio["fecha_cambio"]),
                    "Registro": cambio["clave_primaria"]
                })

                st.markdown("#### Información que se restaurará")

                if cambio["operacion"] == "INSERT":

                    st.info(
                        "Se eliminará el registro que fue creado."
                    )

                elif cambio["operacion"] == "UPDATE":

                    st.info(
                        "Se restaurarán los datos que existían "
                        "antes de la modificación."
                    )

                elif cambio["operacion"] == "DELETE":

                    st.info(
                        "Se recuperará el registro que fue eliminado."
                    )

                with st.expander(
                    "Consultar copia de seguridad anterior"
                ):

                    st.code(
                        _json_seguro(
                            cambio["datos_anteriores"]
                        ),
                        language="json"
                    )

                confirmar = st.checkbox(
                    "Confirmo que deseo revertir esta modificación.",
                    key=f"confirmar_reversion_{cambio_id}"
                )

                if st.button(
                    "↩️ EJECUTAR REVERSIÓN",
                    type="primary",
                    disabled=not confirmar,
                    width="stretch",
                    key=f"ejecutar_reversion_{cambio_id}"
                ):

                    try:

                        revertir_cambio(
                            cambio_id,
                            usuario
                        )

                        st.success(
                            "La modificación fue revertida correctamente."
                        )

                        st.cache_data.clear()

                        st.rerun()

                    except Exception as error:

                        st.error(
                            f"No fue posible revertir el cambio: {error}"
                        )

    st.markdown("---")

    st.caption(
        "INGENIERÍA Y SUMINISTROS J&M S.A.S. | "
        "AUDITORÍA Y CONTROL DEL SISTEMA"
    )

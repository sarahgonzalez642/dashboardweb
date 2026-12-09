from utils.html_utils import render_html
import os
from datetime import datetime

import streamlit as st

from database.plan_anual_db import (
    inicializar_tablas_plan,
    importar_libro_excel,
    obtener_hojas_plan,
    cargar_hoja_plan,
    guardar_hoja_plan,
    eliminar_hoja_plan,
    obtener_resumen_plan,
)

from utils.exportadores_plan_anual import (
    generar_excel_plan_anual,
    generar_pdf_plan_anual,
)

from utils.excel_view import (
    tabla_excel,
    reiniciar_tabla_excel,
)


# ============================================================
# UBICACIÓN DE LA PLANTILLA 2027
# ============================================================

RUTA_PLANTILLA_2027 = os.path.join(
    os.path.dirname(
        os.path.dirname(
            os.path.abspath(__file__)
        )
    ),
    "assets",
    "planes",
    "GSST-FOR-007_Plan_Anual_Trabajo_2026_Plantilla_Vacia.xlsx",
)


# ============================================================
# ESTILOS
# ============================================================

def estilos_plan_anual():

    st.markdown("""
    <style>

    .plan-banner {
        background: linear-gradient(135deg,#242424,#151515);
        border: 1px solid #444;
        border-left: 5px solid #FFC107;
        padding: 22px;
        border-radius: 12px;
        margin-bottom: 20px;
    }

    .plan-banner h2 {
        color: #FFC107;
        margin: 0;
    }

    .plan-banner p {
        color: #BBBBBB;
        margin-bottom: 0;
    }

    .plan-stat {
        background: #202020;
        border: 1px solid #383838;
        border-radius: 12px;
        padding: 18px;
    }

    .plan-stat-label {
        color: #AAAAAA;
        font-size: 13px;
    }

    .plan-stat-value {
        color: #FFC107;
        font-size: 27px;
        font-weight: bold;
    }

    </style>
    """, unsafe_allow_html=True)


# ============================================================
# LIMPIAR ESTADO DE TABLAS
# ============================================================

def _limpiar_estado_tablas():

    for clave in list(st.session_state.keys()):

        if (
            clave.startswith("plan_")
            and clave.endswith(
                ("__df", "__firma", "__ver")
            )
        ):

            del st.session_state[clave]


# ============================================================
# MÓDULO PRINCIPAL
# ============================================================

def render_plan_anual(volver_dashboard_callback):

    estilos_plan_anual()

    # ========================================================
    # ENCABEZADO
    # ========================================================

    col_volver, col_titulo = st.columns([1, 5])

    with col_volver:

        if st.button(
            "⬅️ Volver",
            width="stretch"
        ):
            volver_dashboard_callback()
            st.rerun()

    # ========================================================
    # SELECCIÓN DEL AÑO
    # ========================================================

    anio = st.radio(
        "Selecciona el plan que deseas administrar",
        options=[2026, 2027],
        horizontal=True,
        format_func=lambda x: f"Plan Anual de Trabajo {x}",
        key="selector_anio_plan",
    )

    inicializar_tablas_plan(anio)

    with col_titulo:

        render_html(f"""
        <div class="plan-banner">
            <h2>📅 PLAN ANUAL DE TRABAJO {anio}</h2>
            <p>
                Sistema Integrado de Gestión HSEQ |
                GSST-FOR-007 |
                INGENIERÍA Y SUMINISTROS J&M S.A.S.
            </p>
        </div>
        """)
    # ========================================================
    # CONSULTAR INFORMACIÓN
    # ========================================================

    hojas = obtener_hojas_plan(anio)

    total_hojas, total_registros = (
        obtener_resumen_plan(anio)
    )

    # ========================================================
    # CARGA AUTOMÁTICA DEL EXCEL 2027
    # ========================================================

    if (
        anio == 2027
        and not hojas
        and os.path.isfile(RUTA_PLANTILLA_2027)
    ):

        try:

            with st.spinner(
                "Configurando la plantilla del Plan Anual 2027..."
            ):

                cantidad_hojas, cantidad_registros = (
                    importar_libro_excel(
                        RUTA_PLANTILLA_2027,
                        anio=2027
                    )
                )

            st.success(
                f"Plantilla 2027 cargada: "
                f"{cantidad_hojas} hojas y "
                f"{cantidad_registros} registros."
            )

            st.rerun()

        except Exception as error:

            st.error(
                f"No se pudo cargar automáticamente "
                f"la plantilla: {error}"
            )

    # ========================================================
    # IMPORTAR O ACTUALIZAR EXCEL
    # ========================================================

    with st.expander(
        "📥 Importar o actualizar archivo Excel",
        expanded=not bool(hojas)
    ):

        if anio == 2027:

            st.info(
                "Carga la plantilla GSST-FOR-007 que compartiste. "
                "El sistema cambiará las referencias de 2026 a 2027 "
                "y almacenará este plan separado del año 2026."
            )

        else:

            st.info(
                "Importa o actualiza el libro correspondiente "
                "al Plan Anual 2026."
            )

        archivo = st.file_uploader(
            f"Seleccionar Excel del Plan {anio}",

            type=["xlsx"],

            key=f"archivo_excel_plan_{anio}",
        )

        confirmar = True

        if hojas:

            confirmar = st.checkbox(
                f"Confirmo que deseo reemplazar toda "
                f"la información del Plan {anio}.",

                key=f"confirmar_actualizacion_plan_{anio}",
            )

        if st.button(
            f"📥 Importar todas las hojas del Plan {anio}",

            type="primary",

            disabled=(
                archivo is None
                or not confirmar
            ),

            width="stretch",

            key=f"btn_importar_plan_{anio}",
        ):

            try:

                with st.spinner(
                    "Importando todas las hojas..."
                ):

                    cantidad_hojas, cantidad_registros = (
                        importar_libro_excel(
                            archivo,
                            anio=anio
                        )
                    )

                _limpiar_estado_tablas()

                st.success(
                    f"Importación exitosa: "
                    f"{cantidad_hojas} hojas y "
                    f"{cantidad_registros} registros "
                    f"para {anio}."
                )

                st.rerun()

            except Exception as error:

                st.error(
                    f"Error importando el Excel: {error}"
                )

    # ========================================================
    # VALIDAR INFORMACIÓN
    # ========================================================

    hojas = obtener_hojas_plan(anio)

    if not hojas:

        st.warning(
            f"El Plan Anual {anio} todavía no tiene información. "
            "Carga el archivo Excel para comenzar."
        )

        if anio == 2027:

            st.caption(
                "Para cargar automáticamente la plantilla, "
                "cópiala en la carpeta assets/planes."
            )

        return

    total_hojas, total_registros = (
        obtener_resumen_plan(anio)
    )

    # ========================================================
    # INDICADORES
    # ========================================================

    st.subheader("📊 Resumen general")

    c1, c2, c3 = st.columns(3)

    indicadores = [
        ("Hojas del Excel", total_hojas),
        ("Registros almacenados", total_registros),
        ("Año del plan", anio),
    ]

    for columna, (etiqueta, valor) in zip(
        [c1, c2, c3],
        indicadores
    ):

        with columna:

            render_html(f"""
            <div class="plan-stat">
                <div class="plan-stat-label">
                    {etiqueta}
                </div>
                <div class="plan-stat-value">
                    {valor}
                </div>
            </div>
            """)

    st.markdown("---")

    # ========================================================
    # SELECTOR DE HOJAS
    # ========================================================

    st.subheader(
        f"📚 Hojas del Plan Anual {anio}"
    )

    nombre_hoja = st.selectbox(
        "Selecciona la hoja que deseas consultar:",

        options=hojas,

        key=f"selector_hoja_plan_{anio}",
    )

    # ========================================================
    # CARGAR INFORMACIÓN
    # ========================================================

    df = cargar_hoja_plan(
        nombre_hoja,
        anio=anio
    )

    if df.empty:

        st.warning(
            "Esta hoja no contiene información."
        )

        return

    st.caption(
        f"Total de filas con información: {len(df)}. "
        "Puedes editar las celdas, agregar filas "
        "o eliminar las que ya no necesites."
    )

    # ========================================================
    # TABLA EDITABLE
    # ========================================================

    clave_tabla = (
        f"plan_{anio}_{nombre_hoja}"
    )

    df_editado = tabla_excel(

        df,

        key=clave_tabla,

        editable=True,

        height=600,

        permitir_filas=True,

        columna_numero_fila="Fila Excel",

        letras_columna=False,

        filtro_rapido=True,

        ancho_min_col=130,

        ancho_max_col=450
    )

    # ========================================================
    # GUARDAR MODIFICACIONES
    # ========================================================

    st.markdown("---")

    st.subheader(
        "⚙️ Administración de registros"
    )

    col_guardar, col_descartar = st.columns(2)

    with col_guardar:

        if st.button(
            "💾 Guardar modificaciones",

            type="primary",

            width="stretch",

            key=f"guardar_plan_{anio}",
        ):

            try:

                with st.spinner(
                    "Guardando cambios..."
                ):

                    cantidad = guardar_hoja_plan(
                        nombre_hoja,
                        df_editado,
                        anio=anio
                    )

                reiniciar_tabla_excel(
                    clave_tabla
                )

                st.success(
                    f"Se guardaron {cantidad} registros correctamente."
                )

                st.rerun()

            except Exception as error:

                st.error(
                    f"Error guardando información: {error}"
                )

    with col_descartar:

        if st.button(
            "🔄 Descartar cambios",

            width="stretch",

            key=f"descartar_plan_{anio}",
        ):

            reiniciar_tabla_excel(
                clave_tabla
            )

            st.rerun()

    # ========================================================
    # ELIMINAR HOJA
    # ========================================================

    with st.expander(
        "🗑️ Eliminar registros de esta hoja"
    ):

        st.warning(
            f"Se eliminarán todos los registros "
            f"de la hoja: {nombre_hoja}."
        )

        confirmar_borrar = st.checkbox(
            "Confirmo que deseo eliminar esta información.",

            key=f"confirmar_borrar_{anio}_{nombre_hoja}",
        )

        if st.button(
            "Eliminar registros",

            disabled=not confirmar_borrar,

            key=f"eliminar_hoja_{anio}_{nombre_hoja}",
        ):

            try:

                eliminar_hoja_plan(
                    nombre_hoja,
                    anio=anio
                )

                reiniciar_tabla_excel(
                    clave_tabla
                )

                st.success(
                    "Información eliminada correctamente."
                )

                st.rerun()

            except Exception as error:

                st.error(
                    f"Error eliminando información: {error}"
                )

    # ========================================================
    # EXPORTACIONES
    # ========================================================

    st.markdown("---")

    st.subheader(
        "📤 Exportar información"
    )

    col_pdf, col_excel, col_completo = st.columns(3)

    marca_tiempo = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    # --------------------------------------------------------
    # PDF
    # --------------------------------------------------------

    with col_pdf:

        try:

            archivo_pdf = generar_pdf_plan_anual(
                nombre_hoja,
                anio=anio
            )

            st.download_button(
                "📄 Exportar a PDF",

                data=archivo_pdf,

                file_name=(
                    f"Plan_Anual_{anio}_{marca_tiempo}.pdf"
                ),

                mime="application/pdf",

                width="stretch",

                key=f"pdf_plan_{anio}",
            )

        except Exception as error:

            st.error(
                f"Error generando PDF: {error}"
            )

    # --------------------------------------------------------
    # EXCEL DE UNA HOJA
    # --------------------------------------------------------

    with col_excel:

        try:

            archivo_excel = generar_excel_plan_anual(
                nombre_hoja=nombre_hoja,
                anio=anio
            )

            st.download_button(
                "📊 Exportar hoja a Excel",

                data=archivo_excel,

                file_name=(
                    f"Plan_Anual_{anio}_Hoja_{marca_tiempo}.xlsx"
                ),

                mime=(
                    "application/vnd.openxmlformats-officedocument."
                    "spreadsheetml.sheet"
                ),

                width="stretch",

                key=f"excel_hoja_plan_{anio}",
            )

        except Exception as error:

            st.error(
                f"Error generando Excel: {error}"
            )

    # --------------------------------------------------------
    # EXCEL COMPLETO
    # --------------------------------------------------------

    with col_completo:

        try:

            archivo_completo = generar_excel_plan_anual(
                anio=anio
            )

            st.download_button(
                "📚 Exportar libro completo",

                data=archivo_completo,

                file_name=(
                    f"Plan_Anual_Completo_{anio}_{marca_tiempo}.xlsx"
                ),

                mime=(
                    "application/vnd.openxmlformats-officedocument."
                    "spreadsheetml.sheet"
                ),

                width="stretch",

                key=f"excel_completo_plan_{anio}",
            )

        except Exception as error:

            st.error(
                f"Error exportando libro completo: {error}"
            )

    # ========================================================
    # PIE DE PÁGINA
    # ========================================================

    st.markdown("---")

    st.caption(
        f"INGENIERÍA Y SUMINISTROS J&M S.A.S. | "
        f"SISTEMA INTEGRADO DE GESTIÓN HSEQ | {anio}"
    )

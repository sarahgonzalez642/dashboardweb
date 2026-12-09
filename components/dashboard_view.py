import streamlit as st
import pandas as pd
from datetime import datetime
from html import escape

from utils.html_utils import render_html


def _estilos_inicio():

    st.markdown("""
    <style>

    .inicio-hero {
        background: linear-gradient(135deg,#242424,#151515);
        border: 1px solid #414141;
        border-left: 5px solid #FFC107;
        border-radius: 16px;
        padding: 32px;
        margin-bottom: 22px;
    }

    .inicio-hero h1 {
        color: #FFC107;
        font-size: 30px;
        margin-bottom: 12px;
    }

    .inicio-hero p {
        color: #CCCCCC;
        line-height: 1.8;
        font-size: 15px;
    }

    .inicio-card {
        background: linear-gradient(145deg,#202020,#171717);
        border: 1px solid #383838;
        border-radius: 14px;
        padding: 22px;
        min-height: 155px;
    }

    .inicio-card h3 {
        color: #FFC107;
        font-size: 17px;
    }

    .inicio-card p {
        color: #AAAAAA;
        font-size: 13px;
        line-height: 1.7;
    }

    .inicio-kpi {
        background: #202020;
        border: 1px solid #393939;
        border-radius: 12px;
        padding: 20px;
        text-align: center;
    }

    .inicio-kpi .numero {
        color: #FFC107;
        font-size: 30px;
        font-weight: bold;
    }

    .inicio-kpi .descripcion {
        color: #AAAAAA;
        font-size: 12px;
    }

    </style>
    """, unsafe_allow_html=True)


def _tarjeta(titulo, descripcion, icono):

    render_html(f"""
    <div class="inicio-card">
        <h3>{icono} {titulo}</h3>
        <p>{descripcion}</p>
    </div>
    """)


def render_dashboard(df):

    _estilos_inicio()

    usuario = st.session_state.get(
        "usuario_actual",
        {}
    ) or {}

    nombre = usuario.get("nombre", "Usuario")

    if df is None:
        df = pd.DataFrame()

    nombre_seguro = escape(str(nombre))

    # IMPORTANTE: sin líneas en blanco dentro del HTML (render_html las
    # elimina), de lo contrario Markdown lo muestra como código.
    render_html(
        f"""
        <div class="inicio-hero">
            <h1>INGENIERÍA Y SUMINISTROS J&M S.A.S.</h1>
            <p>
                Bienvenido, <b>{nombre_seguro}</b>.
                Esta es la plataforma corporativa para la
                administración, seguimiento y control de los
                procesos operativos, administrativos y del
                Sistema Integrado de Gestión HSEQ.
            </p>
            <p>
                Desde este espacio puedes consultar la información
                de la empresa, supervisar los indicadores de gestión
                y acceder a los diferentes módulos y servicios
                mediante el menú lateral.
            </p>
        </div>
        """
    )

    # ==================================================
    # INFORMACIÓN GENERAL
    # ==================================================

    st.subheader("🏢 Información corporativa")

    col1, col2 = st.columns(2)

    with col1:

        _tarjeta(
            "Nuestra organización",
            "Ingeniería y Suministros J&M S.A.S. "
            "desarrolla sus actividades en el entorno "
            "empresarial y de servicios para el sector Oil & Gas, "
            "con presencia de operación en Meta, Huila, "
            "Casanare y Bogotá.",
            "🏢"
        )

    with col2:

        _tarjeta(
            "Gestión empresarial",
            "La plataforma integra herramientas para la "
            "administración de riesgos, capacitación del personal, "
            "gestión documental, cumplimiento normativo y "
            "seguimiento del Plan Anual de Trabajo.",
            "⚙️"
        )

    st.markdown("---")

    # ==================================================
    # INDICADORES GENERALES
    # ==================================================

    st.subheader("📊 Resumen general de la plataforma")

    total_registros = len(df)

    total_columnas = (
        len(df.columns)
        if not df.empty
        else 0
    )

    total_vacios = (
        int(df.isna().sum().sum())
        if not df.empty
        else 0
    )

    k1, k2, k3 = st.columns(3)

    indicadores = [
        (total_registros, "Registros en matriz de riesgos"),
        (total_columnas, "Campos de información"),
        (total_vacios, "Valores vacíos")
    ]

    for columna, (valor, descripcion) in zip(
        [k1, k2, k3],
        indicadores
    ):

        with columna:

            render_html(f"""
            <div class="inicio-kpi">
                <div class="numero">{valor:,}</div>
                <div class="descripcion">{descripcion}</div>
            </div>
            """)

    st.markdown("---")

    # ==================================================
    # ÁREAS DE GESTIÓN
    # ==================================================

    st.subheader("🛡️ Áreas de gestión")

    c1, c2 = st.columns(2)

    with c1:

        _tarjeta(
            "Seguridad y Salud en el Trabajo",
            "Consulta y administra la matriz de riesgos, "
            "las actividades de capacitación y los programas "
            "del Plan Anual de Trabajo 2026.",
            "🦺"
        )

    with c2:

        _tarjeta(
            "Gestión legal y cumplimiento",
            "Administra el normograma, consulta requisitos "
            "legales y utiliza herramientas de vigilancia "
            "normativa para apoyar el seguimiento regulatorio.",
            "⚖️"
        )

    c3, c4 = st.columns(2)

    with c3:

        _tarjeta(
            "Gestión del talento humano",
            "Administra la información del personal, "
            "los usuarios y los permisos de acceso "
            "según el rol asignado.",
            "👥"
        )

    with c4:

        _tarjeta(
            "Gestión documental y servicios",
            "Genera códigos QR, documentos y herramientas "
            "de apoyo para los procesos administrativos "
            "y operativos de la organización.",
            "📁"
        )

    st.markdown("---")

    # ==================================================
    # ACCESOS RÁPIDOS
    # ==================================================

    st.subheader("🚀 Accesos rápidos")

    accesos = [
        ("📋 Gestión de Riesgos", "tabla"),
        ("🎓 Capacitaciones", "capacitaciones"),
        ("📅 Plan Anual 2026", "plan_anual"),
        ("⚖️ Matriz Legal", "normograma")
    ]

    columnas = st.columns(4)

    for columna, (titulo, pagina) in zip(
        columnas,
        accesos
    ):

        with columna:

            if st.button(
                titulo,
                key=f"inicio_{pagina}",
                width="stretch",
                type="secondary"
            ):

                st.session_state.pagina_actual = pagina
                st.rerun()

    st.markdown("---")

    # ==================================================
    # PIE DE PÁGINA
    # ==================================================

    render_html(
        f"""
        <div style="text-align:center; padding:20px; color:#888888; font-size:12px;">
            <b style="color:#FFC107;">INGENIERÍA Y SUMINISTROS J&M S.A.S.</b>
            <br>
            Sistema Integrado de Gestión HSEQ
            <br>
            Plataforma corporativa · 2026
            <br><br>
            Última consulta: {datetime.now().strftime('%d/%m/%Y %H:%M')}
        </div>
        """
    )
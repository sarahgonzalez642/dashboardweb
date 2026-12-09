
import streamlit as st
from html import escape

from utils.permisos import (
    tiene_acceso,
    es_superadmin
)

from utils.html_utils import render_html


# ============================================================
# NAVEGACIÓN
# ============================================================

def _navegar(pagina):
    st.session_state.pagina_actual = pagina


def _cerrar_sesion():
    st.session_state.autenticado = False
    st.session_state.usuario_actual = None
    st.session_state.pagina_actual = "dashboard"
    st.session_state.auditoria_session_id = None


# ============================================================
# BOTONES DEL MENÚ
# ============================================================

def _boton_menu(icono, titulo, pagina, pagina_actual):

    usuario = st.session_state.get(
        "usuario_actual", {}
    ) or {}

    # No mostrar módulos sin permiso
    if not tiene_acceso(pagina, usuario):
        return

    # Restricciones adicionales
    if pagina == "empleados":
        if usuario.get("rol") not in ["Super Admin", "Admin"]:
            return

    if pagina == "auditoria":
        if not es_superadmin(usuario):
            return

    activo = pagina_actual == pagina

    st.button(
        f"{icono}  {titulo}",
        key=f"menu_{pagina}",
        type="primary" if activo else "secondary",
        use_container_width=True,
        on_click=_navegar,
        args=(pagina,)
    )


# ============================================================
# MENÚ LATERAL PRINCIPAL
# ============================================================

def render_sidebar():

    usuario = st.session_state.get(
        "usuario_actual", {}
    ) or {}

    pagina_actual = st.session_state.get(
        "pagina_actual", "dashboard"
    )

    nombre = usuario.get("nombre", "Usuario")
    rol = usuario.get("rol", "Usuario")

    nombre_seguro = escape(str(nombre))
    rol_seguro = escape(str(rol))

    superadmin = es_superadmin(usuario)

    with st.sidebar:

        # ----------------------------------------------------
        # LOGO E IDENTIDAD CORPORATIVA
        # ----------------------------------------------------

        try:
            st.image("logo.png", width=190)
        except Exception:
            st.markdown("## 🏢 J&M S.A.S.")

        render_html("""
        <div style="
            text-align:center;
            padding:5px 0 15px 0;
        ">
            <div style="
                color:#FFC107;
                font-weight:800;
                font-size:15px;
            ">
                INGENIERÍA Y SUMINISTROS J&M S.A.S.
            </div>

            <div style="
                color:#AAAAAA;
                font-size:10px;
                margin-top:5px;
            ">
                SISTEMA INTEGRADO DE GESTIÓN
            </div>
        </div>
        """)

        st.markdown("---")

        # ----------------------------------------------------
        # INFORMACIÓN DEL USUARIO
        # ----------------------------------------------------

        st.markdown("### 👤 Usuario")

        render_html(f"""
        <div style="
            background:#202020;
            border:1px solid #393939;
            border-radius:9px;
            padding:12px;
            margin-bottom:10px;
        ">
            <div style="
                color:#F1F1F1;
                font-weight:700;
                font-size:13px;
            ">
                {nombre_seguro}
            </div>

            <div style="
                color:#FFC107;
                font-size:12px;
                margin-top:5px;
            ">
                {rol_seguro}
            </div>
        </div>
        """)

        # ----------------------------------------------------
        # INICIO
        # ----------------------------------------------------

        st.markdown("### 🏠 GENERAL")

        _boton_menu(
            "🏠",
            "Inicio / Dashboard",
            "dashboard",
            pagina_actual
        )

        # ----------------------------------------------------
        # GESTIÓN OPERATIVA
        # ----------------------------------------------------

        st.markdown("---")
        st.markdown("### ⚙️ GESTIÓN OPERATIVA")

        with st.expander(
            "📂 Gestión de operaciones",
            expanded=pagina_actual in [
                "tabla",
                "capacitaciones",
                "qr"
            ]
        ):

            _boton_menu(
                "📋",
                "Gestión de Riesgos",
                "tabla",
                pagina_actual
            )

            _boton_menu(
                "🎓",
                "Capacitaciones",
                "capacitaciones",
                pagina_actual
            )

            _boton_menu(
                "🔳",
                "Generador QR",
                "qr",
                pagina_actual
            )

        # ----------------------------------------------------
        # SISTEMA HSEQ
        # ----------------------------------------------------

        st.markdown("---")
        st.markdown("### 🛡️ SISTEMA HSEQ")

        with st.expander(
            "📋 Programas y planificación",
            expanded=pagina_actual in [
                "plan_anual",
                "inspecciones"
            ]
        ):

            _boton_menu(
                "📅",
                "Plan Anual de Trabajo",
                "plan_anual",
                pagina_actual
            )

            _boton_menu(
                "🔎",
                "Inspecciones de Seguridad",
                "inspecciones",
                pagina_actual
            )

        # ----------------------------------------------------
        # GESTIÓN LEGAL
        # ----------------------------------------------------

        st.markdown("---")
        st.markdown("### ⚖️ GESTIÓN LEGAL")

        with st.expander(
            "📚 Normatividad y cumplimiento",
            expanded=pagina_actual in [
                "normograma",
                "agente_normativo"
            ]
        ):

            _boton_menu(
                "⚖️",
                "Matriz Legal / Normograma",
                "normograma",
                pagina_actual
            )

            _boton_menu(
                "🤖",
                "Vigilancia Normativa IA",
                "agente_normativo",
                pagina_actual
            )

        # ----------------------------------------------------
        # INTELIGENCIA ARTIFICIAL
        # ----------------------------------------------------

        st.markdown("---")
        st.markdown("### 🤖 INTELIGENCIA ARTIFICIAL")

        with st.expander(
            "🧠 Herramientas inteligentes",
            expanded=pagina_actual == "analizador_documentos"
        ):

            _boton_menu(
                "📄",
                "Analizador de Documentos IA",
                "analizador_documentos",
                pagina_actual
            )

        # ----------------------------------------------------
        # ADMINISTRACIÓN
        # ----------------------------------------------------

        if (
            rol in ["Super Admin", "Admin"]
            or superadmin
        ):

            st.markdown("---")
            st.markdown("### 👥 ADMINISTRACIÓN")

            with st.expander(
                "🔐 Administración del sistema",
                expanded=pagina_actual in [
                    "empleados",
                    "auditoria"
                ]
            ):

                _boton_menu(
                    "👥",
                    "Personal y Permisos",
                    "empleados",
                    pagina_actual
                )

                # Auditoría exclusiva del Super Admin
                if superadmin:

                    _boton_menu(
                        "📊",
                        "Auditoría y Control",
                        "auditoria",
                        pagina_actual
                    )

        # ----------------------------------------------------
        # CERRAR SESIÓN
        # ----------------------------------------------------

        st.markdown("---")

        st.button(
            "🚪 Cerrar sesión",
            key="menu_cerrar_sesion",
            use_container_width=True,
            on_click=_cerrar_sesion
        )

        # ----------------------------------------------------
        # PIE DE PÁGINA
        # ----------------------------------------------------

        render_html("""
        <div style="
            text-align:center;
            color:#777777;
            font-size:10px;
            padding:15px 0 5px 0;
        ">
            INGENIERÍA Y SUMINISTROS J&M S.A.S.<br>
            Plataforma corporativa · 2026
        </div>
        """)

import streamlit as st


# ============================================================
# IMPORTACIONES DE COMPONENTES
# ============================================================

from components.login_view import render_login
from components.sidebar_view import render_sidebar

from components.dashboard_view import render_dashboard
from components.editor_view import render_editor
from components.capacitaciones_view import render_capacitaciones
from components.empleados_view import render_empleados
from components.qr_view import render_qr
from components.asistencia_view import render_asistencia
from components.normograma_view import render_normograma
from components.agente_normativo_view import render_agente_normativo
from components.plan_anual_view import render_plan_anual
from components.auditoria_view import render_auditoria
from components.inspecciones_view import render_inspecciones


# ============================================================
# ANALIZADOR DE DOCUMENTOS CON IA
# ============================================================

from components.analizador_documentos_view import (
    render_analizador_documentos
)


# ============================================================
# IMPORTACIONES DE UTILIDADES
# ============================================================

from utils.data_loader import cargar_datos_db

from utils.permisos import (
    MODULOS,
    tiene_acceso,
    es_superadmin
)

# ============================================================
# DECORACIÓN TEMPORAL
# ============================================================

from utils.decoracion_temporada import (
    render_decoracion_navidad
)


# ============================================================
# IMPORTACIONES DE BASES DE DATOS
# ============================================================

from database.normograma_db import (
    inicializar_tablas_normograma
)

from database.plan_anual_db import (
    inicializar_tablas_plan
)

from database.inspecciones_db import (
    inicializar_tablas_inspecciones
)

from database.auditoria_db import (
    inicializar_auditoria,
    establecer_usuario,
    registrar_inicio_sesion,
    actualizar_actividad
)


# ============================================================
# CONFIGURACIÓN GENERAL
# ============================================================

st.set_page_config(
    page_title="J&M S.A.S. | Sistema Corporativo",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ============================================================
# DECORACIÓN TEMPORAL
# ============================================================

# La decoración se activa automáticamente entre
# el 1 de noviembre y el 31 de diciembre.
#
# Al estar ubicada aquí, se muestra de forma global
# independientemente del módulo abierto.

render_decoracion_navidad()


# ============================================================
# ESTILOS GENERALES
# ============================================================

st.markdown("""
<style>

    .stApp {
        background: radial-gradient(
            circle at top,
            #1c1c1c 0%,
            #0d0d0d 65%
        );

        color: #E0E0E0;
    }


    [data-testid="stSidebar"] {
        background: #151515;
        border-right: 1px solid #333333;
    }


    [data-testid="stSidebar"] > div:first-child {
        background: #151515;
    }


    [data-testid="stSidebar"] hr {
        border-color: #383838;
    }


    [data-testid="stSidebar"] h3 {
        color: #FFC107;
    }


    [data-testid="stSidebar"] .stExpander {
        border: 1px solid #383838;
        border-radius: 9px;
        background: #1C1C1C;
    }


    [data-testid="stSidebar"] .stExpander summary {
        color: #E0E0E0;
        font-weight: 600;
    }


    [data-testid="stSidebar"] div.stButton > button {
        text-align: left;
        border-radius: 8px;
        min-height: 40px;
        border: 1px solid #393939;
        background: #202020;
        color: #E0E0E0;
    }


    [data-testid="stSidebar"] div.stButton > button:hover {
        border-color: #FFC107;
        color: #FFC107;
    }


    [data-testid="stSidebar"] div.stButton > button[kind="primary"] {
        background: #FFC107 !important;
        color: #111111 !important;
        border-color: #FFC107 !important;
        font-weight: 700;
    }


    div.stButton > button {
        border-radius: 8px;
        transition: all .2s ease;
    }


    div.stButton > button:hover {
        border-color: #FFC107;
    }


    [data-testid="stMetricValue"] {
        color: #FFC107 !important;
    }


    h1,
    h2,
    h3 {
        color: #F1F1F1;
    }

</style>
""", unsafe_allow_html=True)


# ============================================================
# INICIALIZAR BASES DE DATOS
# ============================================================

try:

    inicializar_tablas_normograma()

except Exception as e:

    st.error(
        f"Error inicializando normograma: {e}"
    )


try:

    inicializar_tablas_plan()

except Exception as e:

    st.error(
        f"Error inicializando Plan Anual: {e}"
    )


try:

    inicializar_tablas_inspecciones()

except Exception as e:

    st.error(
        f"Error inicializando Inspecciones de Seguridad: {e}"
    )


try:

    inicializar_auditoria()

except Exception as e:

    st.error(
        f"Error inicializando auditoría: {e}"
    )


# ============================================================
# ACCESO PÚBLICO A ASISTENCIA
# ============================================================

query_params = st.query_params


if (
    query_params.get("view") == "asistencia"
    and query_params.get("id")
):

    render_asistencia(
        query_params.get("id")
    )

    st.stop()


# ============================================================
# VARIABLES DE SESIÓN
# ============================================================

if "autenticado" not in st.session_state:

    st.session_state.autenticado = False


if "pagina_actual" not in st.session_state:

    st.session_state.pagina_actual = "dashboard"


if "usuario_actual" not in st.session_state:

    st.session_state.usuario_actual = None


if "auditoria_session_id" not in st.session_state:

    st.session_state.auditoria_session_id = None


# ============================================================
# FUNCIONES DE NAVEGACIÓN
# ============================================================

def cambiar_a_dashboard():

    st.session_state.pagina_actual = "dashboard"


def cambiar_a_tabla():

    st.session_state.pagina_actual = "tabla"


def cambiar_a_capacitaciones():

    st.session_state.pagina_actual = "capacitaciones"


def cambiar_a_empleados():

    st.session_state.pagina_actual = "empleados"


def cambiar_a_qr():

    st.session_state.pagina_actual = "qr"


def cambiar_a_normograma():

    st.session_state.pagina_actual = "normograma"


def cambiar_a_agente_normativo():

    st.session_state.pagina_actual = "agente_normativo"


def cambiar_a_plan_anual():

    st.session_state.pagina_actual = "plan_anual"


def cambiar_a_auditoria():

    st.session_state.pagina_actual = "auditoria"


def cambiar_a_inspecciones():

    st.session_state.pagina_actual = "inspecciones"


def cambiar_a_analizador_documentos():

    st.session_state.pagina_actual = "analizador_documentos"


# ============================================================
# AUTENTICACIÓN
# ============================================================

if not st.session_state.autenticado:

    establecer_usuario({})

    render_login()

    st.stop()


# ============================================================
# USUARIO ACTUAL
# ============================================================

usuario = st.session_state.get(
    "usuario_actual",
    {}
) or {}


rol = usuario.get(
    "rol",
    ""
)


username = str(
    usuario.get(
        "username",
        ""
    )
).lower()


# ============================================================
# REGISTRO Y SEGUIMIENTO DE SESIÓN
# ============================================================

try:

    establecer_usuario(usuario)

    session_id = st.session_state.get(
        "auditoria_session_id"
    )


    if not session_id:

        session_id = registrar_inicio_sesion(
            usuario
        )

        st.session_state.auditoria_session_id = (
            session_id
        )

    else:

        actualizar_actividad(
            session_id
        )


except Exception as error:

    st.warning(
        f"No se pudo actualizar el registro de sesión: {error}"
    )


# ============================================================
# VALIDACIÓN CENTRALIZADA DE ACCESOS
# ============================================================

pagina_actual = st.session_state.get(
    "pagina_actual",
    "dashboard"
)


# ============================================================
# VALIDAR ADMINISTRACIÓN DE EMPLEADOS
# ============================================================

if pagina_actual == "empleados":

    if rol not in [
        "Super Admin",
        "Admin"
    ]:

        st.error(
            "No tienes autorización para administrar usuarios."
        )

        st.session_state.pagina_actual = "dashboard"

        st.stop()


# ============================================================
# VALIDAR AUDITORÍA
# ============================================================

if pagina_actual == "auditoria":

    if not es_superadmin(usuario):

        st.error(
            "⛔ El módulo de auditoría es exclusivo "
            "del usuario superadmin."
        )

        st.session_state.pagina_actual = "dashboard"

        st.stop()


# ============================================================
# VALIDAR ACCESO GENERAL
# ============================================================

if not tiene_acceso(
    pagina_actual,
    usuario
):

    st.warning(
        "🔒 No tienes permisos para ingresar a este módulo."
    )


    modulos_disponibles = [

        modulo

        for modulo in MODULOS

        if tiene_acceso(
            modulo,
            usuario
        )

        and (
            modulo != "empleados"
            or rol in [
                "Super Admin",
                "Admin"
            ]
        )

        and (
            modulo != "auditoria"
            or es_superadmin(usuario)
        )
    ]


    if modulos_disponibles:

        st.session_state.pagina_actual = (
            modulos_disponibles[0]
        )

        st.rerun()

    else:

        st.error(
            "Tu usuario no tiene módulos habilitados. "
            "Contacta al administrador."
        )

        st.stop()


# ============================================================
# BARRA LATERAL CORPORATIVA
# ============================================================

render_sidebar()


# ============================================================
# CARGAR INFORMACIÓN
# ============================================================

df_actual = cargar_datos_db()

pagina = st.session_state.pagina_actual


# ============================================================
# INICIO / DASHBOARD CORPORATIVO
# ============================================================

if pagina == "dashboard":

    render_dashboard(
        df_actual
    )


# ============================================================
# GESTIÓN DE RIESGOS
# ============================================================

elif pagina == "tabla":

    render_editor(
        df_actual,
        cambiar_a_dashboard
    )


# ============================================================
# CAPACITACIONES
# ============================================================

elif pagina == "capacitaciones":

    render_capacitaciones(
        cambiar_a_dashboard
    )


# ============================================================
# PERSONAL Y PERMISOS
# ============================================================

elif pagina == "empleados":

    render_empleados(
        cambiar_a_dashboard
    )


# ============================================================
# GENERADOR QR
# ============================================================

elif pagina == "qr":

    render_qr(
        cambiar_a_dashboard
    )


# ============================================================
# MATRIZ LEGAL / NORMOGRAMA
# ============================================================

elif pagina == "normograma":

    render_normograma(
        cambiar_a_dashboard,
        cambiar_a_agente_normativo
    )


# ============================================================
# VIGILANCIA NORMATIVA IA
# ============================================================

elif pagina == "agente_normativo":

    render_agente_normativo(
        cambiar_a_dashboard,
        cambiar_a_normograma
    )


# ============================================================
# PLAN ANUAL DE TRABAJO
# ============================================================

elif pagina == "plan_anual":

    render_plan_anual(
        cambiar_a_dashboard
    )


# ============================================================
# INSPECCIONES DE SEGURIDAD
# ============================================================

elif pagina == "inspecciones":

    render_inspecciones(
        cambiar_a_dashboard
    )


# ============================================================
# AUDITORÍA Y CONTROL
# ============================================================

elif pagina == "auditoria":

    render_auditoria(
        cambiar_a_dashboard
    )


# ============================================================
# ANALIZADOR DE DOCUMENTOS CON IA
# ============================================================

elif pagina == "analizador_documentos":

    render_analizador_documentos(
        cambiar_a_dashboard
    )


# ============================================================
# CONTROL DE RUTAS NO RECONOCIDAS
# ============================================================

else:

    st.session_state.pagina_actual = "dashboard"

    st.rerun()
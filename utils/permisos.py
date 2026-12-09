
import streamlit as st




MODULOS = {
    "dashboard": "Dashboard",
    "tabla": "Gestión de riesgos",
    "inspecciones": "Inspecciones de seguridad",
    "capacitaciones": "Capacitaciones",
    "qr": "Generador QR",
    "plan_anual": "Plan anual de trabajo",
    "normograma": "Matriz legal / Normograma",
    "agente_normativo": "Agente normativo IA",
    "analizador_documentos": "Analizador de documentos con IA",
    "empleados": "Personal y permisos",
    "auditoria": "Auditoría y control del sistema",
}




def es_superadmin(usuario=None):

    usuario = usuario or st.session_state.get(
        "usuario_actual"
    ) or {}

    return (
        str(usuario.get("username", "")).lower() == "superadmin"
        and usuario.get("rol") == "Super Admin"
    )


def permisos_completos(puede_editar=True):

    return {
        modulo: {
            "acceso": True,
            "editar": puede_editar
        }
        for modulo in MODULOS
    }


def obtener_permisos(usuario=None):

    usuario = usuario or st.session_state.get(
        "usuario_actual"
    ) or {}

    if es_superadmin(usuario):

        return permisos_completos(True)

    permisos = usuario.get("permisos_modulos")

    if not isinstance(permisos, dict) or not permisos:

        permisos = permisos_completos(
            bool(usuario.get("puede_editar", False))
        )

    resultado = {}

    for modulo in MODULOS:

        # Auditoría no se habilita a usuarios diferentes
        # del superadministrador.
        if modulo == "auditoria":

            resultado[modulo] = {
                "acceso": False,
                "editar": False
            }

            continue

        configuracion = permisos.get(modulo, {})

        if not isinstance(configuracion, dict):
            configuracion = {}

        acceso = bool(
            configuracion.get("acceso", False)
        )

        editar = bool(
            configuracion.get("editar", False)
        )

        resultado[modulo] = {
            "acceso": acceso,
            "editar": acceso and editar
        }

    return resultado


def tiene_acceso(modulo, usuario=None):

    permisos = obtener_permisos(usuario)

    if modulo not in permisos:
        return False

    return permisos[modulo]["acceso"]


def puede_editar_modulo(modulo, usuario=None):

    permisos = obtener_permisos(usuario)

    if modulo not in permisos:
        return False

    return (
        permisos[modulo]["acceso"]
        and permisos[modulo]["editar"]
    )


def validar_acceso(modulo):

    if not tiene_acceso(modulo):

        st.error(
            "⛔ No tienes autorización para acceder a este módulo. "
            "Solicita los permisos al administrador."
        )

        return False

    return True


def validar_edicion(modulo):

    if not tiene_acceso(modulo):

        st.error(
            "No tienes acceso a este módulo."
        )

        return False

    if not puede_editar_modulo(modulo):

        st.warning(
            "🔒 Tienes acceso de consulta, pero no tienes "
            "autorización para modificar información."
        )

        return False

    return True

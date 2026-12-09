import json

import bcrypt
import streamlit as st

from utils.data_loader import (
    actualizar_empleado,
    cargar_empleados,
    contar_super_admins,
    guardar_empleado,
)
from utils.permisos import MODULOS

ROLES = ["Usuario / Empleado", "Admin", "Super Admin"]


def _inyectar_estilos_empleados():

    st.markdown("""
        <style>

        .stApp {
            background: radial-gradient(
                circle at top,
                #1c1c1c 0%,
                #0d0d0d 65%
            ) !important;
        }

        .jm-stat {
            background: linear-gradient(
                145deg,
                #1E1E1E,
                #171717
            );
            border-radius: 14px;
            border: 1px solid #333;
            padding: 16px;
        }

        .jm-stat .val {
            font-size: 1.6rem;
            font-weight: 800;
            color: #FFC107;
        }

        .jm-stat .lbl {
            font-size: 0.8rem;
            color: #AAA;
        }

        .permiso-card {
            background: #202020;
            border: 1px solid #393939;
            border-radius: 10px;
            padding: 12px;
            margin-bottom: 8px;
        }

        div[data-testid="stForm"] {
            background: #191919 !important;
            border-radius: 15px !important;
            border: 1px solid #333 !important;
            padding: 20px !important;
        }

        </style>
    """, unsafe_allow_html=True)


# =========================================================
# UTILIDADES DE PERMISOS
# =========================================================

def _permisos_vacios():

    return {
        modulo: {
            "acceso": False,
            "editar": False
        }
        for modulo in MODULOS
    }


def _obtener_permisos_usuario(usuario):
    """Normaliza los permisos guardados de un usuario (dict, str JSON o vacío)."""

    permisos = usuario.get("permisos_modulos", {})

    if isinstance(permisos, str):
        try:
            permisos = json.loads(permisos)
        except Exception:
            permisos = {}

    if not isinstance(permisos, dict):
        permisos = {}

    resultado = _permisos_vacios()

    for modulo in MODULOS:

        configuracion = permisos.get(modulo, {})

        if not isinstance(configuracion, dict):
            continue

        resultado[modulo]["acceso"] = bool(
            configuracion.get("acceso", False)
        )

        resultado[modulo]["editar"] = (
            resultado[modulo]["acceso"]
            and bool(configuracion.get("editar", False))
        )

    return resultado


def _resumen_permisos(permisos):

    accesos = [
        MODULOS[m]
        for m, p in permisos.items()
        if m in MODULOS and p.get("acceso")
    ]

    ediciones = [
        MODULOS[m]
        for m, p in permisos.items()
        if m in MODULOS and p.get("editar")
    ]

    return accesos, ediciones


def _color_por_rol(valor):

    colores = {
        "Super Admin": (
            "background-color: rgba(255,193,7,0.18);"
            "color:#FFC107;font-weight:700;"
        ),
        "Admin": (
            "background-color: rgba(33,150,243,0.18);"
            "color:#64B5F6;font-weight:700;"
        ),
        "Usuario / Empleado": (
            "background-color: rgba(158,158,158,0.18);"
            "color:#BDBDBD;font-weight:600;"
        )
    }

    return colores.get(valor, "")


def _texto(valor):
    """Convierte valores None/NaN de la base de datos en texto vacío."""

    if valor is None:
        return ""

    try:
        if valor != valor:  # NaN
            return ""
    except Exception:
        pass

    return str(valor)


# =========================================================
# CALLBACKS DEL EDITOR (acciones rápidas sobre permisos)
# =========================================================

def _marcar_accesos(prefijo, valor):

    for modulo in MODULOS:
        st.session_state[f"{prefijo}_acc_{modulo}"] = valor

        if not valor:
            st.session_state[f"{prefijo}_edit_{modulo}"] = False


def _marcar_ediciones(prefijo):

    for modulo in MODULOS:
        st.session_state[f"{prefijo}_acc_{modulo}"] = True
        st.session_state[f"{prefijo}_edit_{modulo}"] = True


# =========================================================
# EDITOR DE USUARIO
# =========================================================

def _render_editor_usuario(fila, usuario_actual):
    """Formulario para editar datos, credenciales y permisos de un usuario."""

    uid = int(fila["id"])
    rol_actor = usuario_actual.get("rol")
    rol_objetivo = _texto(fila.get("rol")) or "Usuario / Empleado"

    # Un Admin no puede modificar cuentas de Super Admin.
    if rol_objetivo == "Super Admin" and rol_actor != "Super Admin":

        st.warning(
            "🔒 Solo un Super Administrador puede modificar "
            "una cuenta de Super Administrador."
        )
        return

    # El prefijo incluye una versión para limpiar los campos tras guardar.
    version = st.session_state.get("edicion_version", 0)
    prefijo = f"ed{uid}_v{version}"

    permisos_actuales = _obtener_permisos_usuario(fila)

    # ---- Estado inicial de los widgets (se carga una sola vez) ----

    valores_iniciales = {
        f"{prefijo}_nombre": _texto(fila.get("nombre")),
        f"{prefijo}_correo": _texto(fila.get("correo")),
        f"{prefijo}_celular": _texto(fila.get("celular")),
        f"{prefijo}_direccion": _texto(fila.get("direccion")),
        f"{prefijo}_cargo": _texto(fila.get("cargo")),
        f"{prefijo}_username": _texto(fila.get("username")),
        f"{prefijo}_rol": (
            rol_objetivo if rol_objetivo in ROLES else ROLES[0]
        ),
        f"{prefijo}_pass1": "",
        f"{prefijo}_pass2": "",
    }

    for modulo in MODULOS:
        valores_iniciales[f"{prefijo}_acc_{modulo}"] = (
            permisos_actuales[modulo]["acceso"]
        )
        valores_iniciales[f"{prefijo}_edit_{modulo}"] = (
            permisos_actuales[modulo]["editar"]
        )

    for clave, valor in valores_iniciales.items():
        if clave not in st.session_state:
            st.session_state[clave] = valor

    # ---- Encabezado ----

    st.markdown("---")

    st.subheader(
        f"✏️ Editar usuario: {_texto(fila.get('nombre'))}"
    )

    st.caption(
        f"ID {uid} · Usuario actual de ingreso: "
        f"**{_texto(fila.get('username'))}**"
    )

    # ---- Datos personales ----

    st.markdown("##### 🧑 Datos del usuario")

    col1, col2 = st.columns(2)

    with col1:

        st.text_input(
            "🧑 Nombre completo",
            key=f"{prefijo}_nombre"
        )

        st.text_input(
            "📧 Correo electrónico",
            key=f"{prefijo}_correo"
        )

        st.text_input(
            "📱 Número de celular",
            key=f"{prefijo}_celular"
        )

    with col2:

        st.text_input(
            "📍 Dirección",
            key=f"{prefijo}_direccion"
        )

        st.text_input(
            "💼 Cargo en la empresa",
            key=f"{prefijo}_cargo"
        )

        # Un Admin no puede asignar el rol Super Admin.
        roles_disponibles = (
            ROLES
            if rol_actor == "Super Admin"
            else [r for r in ROLES if r != "Super Admin"]
        )

        if st.session_state[f"{prefijo}_rol"] not in roles_disponibles:
            st.session_state[f"{prefijo}_rol"] = roles_disponibles[0]

        st.selectbox(
            "🏷️ Rol del usuario",
            roles_disponibles,
            key=f"{prefijo}_rol"
        )

    # ---- Credenciales ----

    st.markdown("##### 🔐 Credenciales de acceso")

    col3, col4, col5 = st.columns(3)

    with col3:

        st.text_input(
            "👤 Nombre de usuario (login)",
            key=f"{prefijo}_username"
        )

    with col4:

        st.text_input(
            "🔑 Nueva contraseña",
            type="password",
            key=f"{prefijo}_pass1",
            help="Déjala vacía si no quieres cambiar la contraseña."
        )

    with col5:

        st.text_input(
            "🔁 Confirmar nueva contraseña",
            type="password",
            key=f"{prefijo}_pass2"
        )

    st.caption(
        "Si dejas la contraseña vacía, el usuario conserva "
        "la contraseña actual."
    )

    # ---- Permisos ----

    rol_elegido = st.session_state[f"{prefijo}_rol"]
    es_super_admin = rol_elegido == "Super Admin"

    st.markdown("##### 🛡️ Accesos y permisos por módulo")

    if es_super_admin:

        st.info(
            "👑 Los Super Administradores tienen acceso y "
            "edición en TODOS los módulos automáticamente."
        )

    else:

        b1, b2, b3 = st.columns(3)

        with b1:
            st.button(
                "☑️ Acceso a todos",
                key=f"{prefijo}_btn_todos",
                width="stretch",
                on_click=_marcar_accesos,
                args=(prefijo, True)
            )

        with b2:
            st.button(
                "⬜ Quitar todos",
                key=f"{prefijo}_btn_ninguno",
                width="stretch",
                on_click=_marcar_accesos,
                args=(prefijo, False)
            )

        with b3:
            st.button(
                "✏️ Acceso y edición en todos",
                key=f"{prefijo}_btn_editar_todos",
                width="stretch",
                on_click=_marcar_ediciones,
                args=(prefijo,)
            )

        h1, h2, h3 = st.columns([3, 1.2, 1.2])

        h1.markdown("**Módulo**")
        h2.markdown("**Acceso**")
        h3.markdown("**Modificar**")

        for modulo, nombre_modulo in MODULOS.items():

            c1, c2, c3 = st.columns([3, 1.2, 1.2])

            c1.markdown(nombre_modulo)

            acceso = c2.checkbox(
                f"Acceso a {nombre_modulo}",
                key=f"{prefijo}_acc_{modulo}",
                label_visibility="collapsed"
            )

            # La edición requiere acceso al módulo.
            if not acceso:
                st.session_state[f"{prefijo}_edit_{modulo}"] = False

            c3.checkbox(
                f"Modificar {nombre_modulo}",
                key=f"{prefijo}_edit_{modulo}",
                disabled=not acceso,
                label_visibility="collapsed"
            )

    # ---- Construir permisos finales ----

    if es_super_admin:

        permisos_finales = {
            modulo: {"acceso": True, "editar": True}
            for modulo in MODULOS
        }

    else:

        permisos_finales = {}

        for modulo in MODULOS:

            acceso = bool(
                st.session_state.get(f"{prefijo}_acc_{modulo}", False)
            )

            editar = bool(
                st.session_state.get(f"{prefijo}_edit_{modulo}", False)
            )

            permisos_finales[modulo] = {
                "acceso": acceso,
                "editar": acceso and editar
            }

    accesos, ediciones = _resumen_permisos(permisos_finales)

    st.write(
        f"**Módulos habilitados:** {len(accesos)}  ·  "
        f"**Módulos con edición:** {len(ediciones)}"
    )

    # ---- Guardar / cancelar ----

    col_g, col_c = st.columns([2, 1])

    with col_c:

        if st.button(
            "✖️ Cancelar edición",
            key=f"{prefijo}_cancelar",
            width="stretch"
        ):
            st.session_state["edicion_version"] = version + 1
            st.session_state["tabla_usuarios_reiniciar"] = (
                st.session_state.get("tabla_usuarios_reiniciar", 0) + 1
            )
            st.rerun()

    with col_g:

        guardar = st.button(
            "💾 Guardar cambios del usuario",
            key=f"{prefijo}_guardar",
            type="primary",
            width="stretch"
        )

    if not guardar:
        return

    # ---- Validaciones ----

    nombre = st.session_state[f"{prefijo}_nombre"].strip()
    username = st.session_state[f"{prefijo}_username"].strip()
    pass1 = st.session_state[f"{prefijo}_pass1"]
    pass2 = st.session_state[f"{prefijo}_pass2"]

    if not nombre or not username:

        st.error("El nombre y el nombre de usuario son obligatorios.")
        return

    if " " in username:

        st.error("El nombre de usuario no puede contener espacios.")
        return

    if pass1 or pass2:

        if len(pass1) < 8:
            st.error("La nueva contraseña debe tener al menos 8 caracteres.")
            return

        if pass1 != pass2:
            st.error("Las contraseñas no coinciden.")
            return

    if not es_super_admin and not any(
        p["acceso"] for p in permisos_finales.values()
    ):

        st.error("Debes asignar acceso al menos a un módulo.")
        return

    # No dejar el sistema sin Super Administradores.
    if (
        rol_objetivo == "Super Admin"
        and not es_super_admin
        and contar_super_admins(excluir_id=uid) == 0
    ):

        st.error(
            "No puedes quitar el rol al único Super Administrador. "
            "Primero crea o asigna otro Super Administrador."
        )
        return

    # Nombre de usuario único (sin contar al propio usuario).
    df_actual = cargar_empleados()

    repetido = (
        not df_actual.empty
        and (
            df_actual[df_actual["id"].astype(int) != uid]["username"]
            .astype(str)
            .str.lower()
            .eq(username.lower())
            .any()
        )
    )

    if repetido:

        st.error("Ese nombre de usuario ya está registrado por otro usuario.")
        return

    # ---- Guardar ----

    try:

        nuevo_hash = (
            bcrypt.hashpw(
                pass1.encode("utf-8"),
                bcrypt.gensalt()
            ).decode("utf-8")
            if pass1
            else None
        )

        datos = {
            "nombre": nombre,
            "correo": st.session_state[f"{prefijo}_correo"].strip(),
            "celular": st.session_state[f"{prefijo}_celular"].strip(),
            "direccion": st.session_state[f"{prefijo}_direccion"].strip(),
            "cargo": st.session_state[f"{prefijo}_cargo"].strip(),
            "puede_editar": any(
                p["editar"] for p in permisos_finales.values()
            ),
            "rol": rol_elegido,
            "username": username,
            "permisos_modulos": permisos_finales,
        }

        filas = actualizar_empleado(uid, datos, nuevo_hash)

        if not filas:
            st.error("No se encontró el usuario para actualizarlo.")
            return

        # Si el usuario editado es quien tiene la sesión abierta,
        # se actualiza su sesión para que los cambios apliquen ya.
        id_sesion = usuario_actual.get("id")

        if (
            (id_sesion is not None and int(id_sesion) == uid)
            or usuario_actual.get("username") == _texto(fila.get("username"))
        ):
            sesion = dict(usuario_actual)
            sesion.update({
                "id": uid,
                "nombre": nombre,
                "rol": rol_elegido,
                "username": username,
                "correo": datos["correo"],
                "puede_editar": datos["puede_editar"],
                "permisos_modulos": permisos_finales,
            })
            st.session_state.usuario_actual = sesion

        mensaje = f"Usuario «{nombre}» actualizado correctamente."

        if pass1:
            mensaje += " Se cambió su contraseña."

        if username != _texto(fila.get("username")):
            mensaje += f" Nuevo usuario de ingreso: {username}."

        st.session_state["usuarios_flash_ok"] = mensaje
        st.session_state["edicion_version"] = version + 1

        st.rerun()

    except Exception as e:

        st.error(f"No se pudo actualizar el usuario: {e}")


# =========================================================
# VISTA PRINCIPAL
# =========================================================

def render_empleados(volver_dashboard_callback):

    _inyectar_estilos_empleados()

    usuario_actual = st.session_state.get(
        "usuario_actual", {}
    ) or {}

    if usuario_actual.get("rol") not in [
        "Super Admin",
        "Admin"
    ]:

        st.error(
            "No tienes autorización para administrar usuarios."
        )
        return

    if st.button("⬅️ Volver al Dashboard General"):
        volver_dashboard_callback()
        st.rerun()

    col_l1, col_l2 = st.columns([1.2, 6])

    with col_l1:
        try:
            st.image("logo.png", width=140)
        except Exception:
            pass

    with col_l2:
        st.markdown(
            """
            <h4 style="color:#FFC107;">
                INGENIERÍA Y SUMINISTROS J&M S.A.S.
            </h4>
            """,
            unsafe_allow_html=True
        )

        st.title("👥 Gestión de Usuarios y Permisos")

    st.write(
        "Crea usuarios, edita sus datos, credenciales de ingreso "
        "y configura individualmente sus accesos y permisos "
        "de modificación."
    )

    mensaje_ok = st.session_state.pop("usuarios_flash_ok", None)

    if mensaje_ok:
        st.success(mensaje_ok)

    df_preview = cargar_empleados()

    total_emp = len(df_preview)

    total_admins = (
        int(
            df_preview["rol"].isin(
                ["Super Admin", "Admin"]
            ).sum()
        )
        if not df_preview.empty else 0
    )

    total_editores = (
        int(df_preview["puede_editar"].fillna(False).sum())
        if not df_preview.empty and "puede_editar" in df_preview.columns
        else 0
    )

    c1, c2, c3 = st.columns(3)

    with c1:
        st.markdown(
            f"""
            <div class="jm-stat">
                <div class="val">{total_emp}</div>
                <div class="lbl">Usuarios registrados</div>
            </div>
            """,
            unsafe_allow_html=True
        )

    with c2:
        st.markdown(
            f"""
            <div class="jm-stat">
                <div class="val">{total_admins}</div>
                <div class="lbl">Administradores</div>
            </div>
            """,
            unsafe_allow_html=True
        )

    with c3:
        st.markdown(
            f"""
            <div class="jm-stat">
                <div class="val">{total_editores}</div>
                <div class="lbl">Usuarios con edición</div>
            </div>
            """,
            unsafe_allow_html=True
        )

    st.markdown("---")

    # =====================================================
    # CREAR USUARIO
    # =====================================================

    roles_creacion = (
        ROLES
        if usuario_actual.get("rol") == "Super Admin"
        else [r for r in ROLES if r != "Super Admin"]
    )

    with st.form(
        "form_nuevo_empleado",
        clear_on_submit=True
    ):

        st.subheader("➕ Registrar nuevo usuario")

        col1, col2 = st.columns(2)

        with col1:

            nombre = st.text_input(
                "🧑 Nombre completo"
            )

            correo = st.text_input(
                "📧 Correo electrónico"
            )

            celular = st.text_input(
                "📱 Número de celular"
            )

        with col2:

            direccion = st.text_input(
                "📍 Dirección"
            )

            cargo = st.text_input(
                "💼 Cargo en la empresa"
            )

            rol = st.selectbox(
                "🏷️ Rol del usuario",
                roles_creacion
            )

        st.markdown("---")

        st.subheader("🔐 Credenciales de acceso")

        col3, col4 = st.columns(2)

        with col3:

            username = st.text_input(
                "👤 Nombre de usuario"
            )

        with col4:

            password = st.text_input(
                "🔑 Contraseña",
                type="password"
            )

        st.markdown("---")

        st.subheader("🛡️ Configuración de accesos y permisos")

        st.info(
            "Selecciona los módulos a los que podrá ingresar "
            "el usuario y define en cuáles podrá modificar "
            "información."
        )

        seleccionar_todos = st.checkbox(
            "☑️ Dar acceso a TODOS los módulos",
            value=False,
            key="nuevo_usuario_todos"
        )

        st.markdown("---")

        st.markdown("### 📋 Permisos por módulo")

        permisos = {}

        for modulo, nombre_modulo in MODULOS.items():

            st.markdown(
                f"**{nombre_modulo}**"
            )

            col_acceso, col_editar = st.columns(2)

            with col_acceso:

                acceso = st.checkbox(
                    f"Acceso a {nombre_modulo}",
                    value=seleccionar_todos,
                    key=f"nuevo_acceso_{modulo}"
                )

            with col_editar:

                editar = st.checkbox(
                    f"Modificar {nombre_modulo}",
                    value=False,
                    key=f"nuevo_editar_{modulo}"
                )

            # La edición requiere acceso al módulo.

            permisos[modulo] = {
                "acceso": bool(
                    seleccionar_todos or acceso
                ),
                "editar": bool(
                    (seleccionar_todos or acceso)
                    and editar
                )
            }

            st.markdown("---")

        accesos_asignados, ediciones_asignadas = (
            _resumen_permisos(permisos)
        )

        st.markdown("### 📊 Resumen de permisos")

        st.write(
            f"**Módulos habilitados:** {len(accesos_asignados)}"
        )

        st.write(
            f"**Módulos con edición:** {len(ediciones_asignadas)}"
        )

        puede_editar = any(
            p["editar"] for p in permisos.values()
        )

        btn_guardar = st.form_submit_button(
            "💾 Guardar y crear usuario",
            type="primary",
            width="stretch"
        )

        if btn_guardar:

            if not nombre.strip() or not username.strip() or not password:

                st.error(
                    "Completa los campos obligatorios: "
                    "nombre, usuario y contraseña."
                )

            elif len(password) < 8:

                st.error(
                    "La contraseña debe tener al menos "
                    "8 caracteres."
                )

            elif not any(
                p["acceso"] for p in permisos.values()
            ):

                st.error(
                    "Debes asignar acceso al menos a un módulo."
                )

            else:

                df_actual = cargar_empleados()

                existe = (
                    not df_actual.empty
                    and df_actual["username"]
                    .astype(str)
                    .str.lower()
                    .eq(username.strip().lower())
                    .any()
                )

                if existe:

                    st.error(
                        "Ese nombre de usuario ya está registrado."
                    )

                else:

                    try:

                        nuevo_id = (
                            int(df_actual["id"].max()) + 1
                            if not df_actual.empty
                            else 1
                        )

                        hashed = bcrypt.hashpw(
                            password.encode("utf-8"),
                            bcrypt.gensalt()
                        ).decode("utf-8")

                        nuevo_usuario = {
                            "id": nuevo_id,
                            "nombre": nombre.strip(),
                            "correo": correo.strip(),
                            "celular": celular.strip(),
                            "direccion": direccion.strip(),
                            "cargo": cargo.strip(),
                            "puede_editar": puede_editar,
                            "rol": rol,
                            "username": username.strip(),
                            "password_hash": hashed,
                            "permisos_modulos": permisos
                        }

                        guardar_empleado(nuevo_usuario)

                        st.success(
                            f"Usuario {nombre} creado correctamente."
                        )

                        st.rerun()

                    except Exception as e:

                        st.error(
                            f"No se pudo crear el usuario: {e}"
                        )

    # =====================================================
    # LISTADO DE USUARIOS + EDICIÓN
    # =====================================================

    st.markdown("---")

    st.subheader("📋 Usuarios registrados")

    df_empleados = cargar_empleados()

    if df_empleados.empty:

        st.info(
            "Todavía no hay usuarios registrados."
        )
        return

    df_empleados = df_empleados.reset_index(drop=True)

    df_mostrar = df_empleados.drop(
        columns=["password_hash"],
        errors="ignore"
    ).copy()

    if "permisos_modulos" in df_mostrar.columns:

        def _resumen_fila(valor, rol):

            if rol == "Super Admin":
                return "Todos (Super Admin)"

            accesos, _ = _resumen_permisos(
                _obtener_permisos_usuario({"permisos_modulos": valor})
            )

            return ", ".join(accesos) if accesos else "Sin accesos"

        df_mostrar["permisos_modulos"] = [
            _resumen_fila(valor, rol)
            for valor, rol in zip(
                df_mostrar["permisos_modulos"],
                df_mostrar["rol"]
            )
        ]

        df_mostrar = df_mostrar.rename(
            columns={
                "permisos_modulos": "Módulos habilitados"
            }
        )

    if "rol" in df_mostrar.columns:

        estilos = df_mostrar.style.map(
            _color_por_rol,
            subset=["rol"]
        )

    else:

        estilos = df_mostrar

    st.caption(
        "👆 Selecciona la casilla de una fila para editar "
        "ese usuario (datos, usuario/contraseña de ingreso y permisos)."
    )

    evento = st.dataframe(
        estilos,
        width="stretch",
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        key=f"tabla_usuarios_{st.session_state.get('tabla_usuarios_reiniciar', 0)}"
    )

    filas_seleccionadas = []

    try:
        filas_seleccionadas = list(evento.selection.rows)
    except Exception:
        filas_seleccionadas = []

    if not filas_seleccionadas:

        st.info(
            "Selecciona un usuario de la tabla para editarlo."
        )
        return

    indice = filas_seleccionadas[0]

    if indice >= len(df_empleados):
        return

    fila = df_empleados.iloc[indice].to_dict()

    _render_editor_usuario(fila, usuario_actual)
from sqlalchemy import inspect
import pandas as pd
import json
from sqlalchemy import text, bindparam
import bcrypt
from database.conexion import obtener_motor

engine = obtener_motor()
TABLA_RIESGOS = "matriz_riesgos"
TABLA_CAPACITACIONES = "capacitaciones"
TABLA_EMPLEADOS = "empleados_usuarios"
TABLA_ASISTENCIAS = "asistencias_capacitaciones"

def cargar_datos_db():
    try:
        with engine.connect() as conn:
            df = pd.read_sql(f"SELECT * FROM {TABLA_RIESGOS}", conn)
            for col in df.columns:
                if df[col].dtype == 'object':
                    df[col] = df[col].apply(lambda x: x.encode('latin1', errors='ignore').decode('utf-8', errors='ignore') if isinstance(x, str) else x)
            return df
    except Exception as e:
        return pd.DataFrame()


def guardar_datos_db(df_editado):

    if df_editado is None:
        raise ValueError("No se recibieron datos.")

    tabla = TABLA_RIESGOS

    if df_editado.columns.empty:
        raise ValueError("La tabla no tiene columnas.")

    with engine.begin() as conn:

        existe = inspect(conn).has_table(
            tabla,
            schema="public"
        )

        if not existe:

            df_editado.to_sql(
                tabla,
                conn,
                if_exists="fail",
                index=False
            )

            conn.execute(text("""
                CREATE TRIGGER trg_auditoria_registro
                AFTER INSERT OR UPDATE OR DELETE
                ON public.matriz_riesgos
                FOR EACH ROW
                EXECUTE FUNCTION public.fn_auditoria_registro()
            """))

        else:

            conn.execute(
                text('DELETE FROM public."matriz_riesgos"')
            )

            df_editado.to_sql(
                tabla,
                conn,
                if_exists="append",
                index=False
            )


def cargar_capacitaciones():
    try:
        with engine.connect() as conn:
            return pd.read_sql(f"SELECT * FROM {TABLA_CAPACITACIONES}", conn)
    except:
        return pd.DataFrame(columns=["id", "nombre", "empleados", "fecha_inicio", "fecha_fin", "link_asistencia", "material_nombre"])


def guardar_capacitacion(nueva_cap):

    df_caps = cargar_capacitaciones()

    df_nueva = pd.DataFrame([nueva_cap])

    df_final = pd.concat(
        [df_caps, df_nueva],
        ignore_index=True
    )

    with engine.begin() as conn:

        existe = inspect(conn).has_table(
            TABLA_CAPACITACIONES,
            schema="public"
        )

        if not existe:

            df_final.to_sql(
                TABLA_CAPACITACIONES,
                conn,
                if_exists="fail",
                index=False
            )

        else:

            conn.execute(
                text(
                    'DELETE FROM public."capacitaciones"'
                )
            )

            df_final.to_sql(
                TABLA_CAPACITACIONES,
                conn,
                if_exists="append",
                index=False
            )


# ============================================================
# GESTIÓN DE EMPLEADOS, USUARIOS Y PERMISOS
# ============================================================

def inicializar_permisos_empleados():

    with engine.begin() as conn:

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS empleados_usuarios (
                id BIGINT PRIMARY KEY,
                nombre VARCHAR(200) NOT NULL,
                correo VARCHAR(200),
                celular VARCHAR(50),
                direccion TEXT,
                cargo VARCHAR(150),
                puede_editar BOOLEAN DEFAULT FALSE,
                rol VARCHAR(50) DEFAULT 'Usuario / Empleado',
                username VARCHAR(100) UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                permisos_modulos JSONB DEFAULT '{}'::jsonb
            )
        """))

        conn.execute(text("""
            ALTER TABLE empleados_usuarios
            ADD COLUMN IF NOT EXISTS permisos_modulos JSONB
            DEFAULT '{}'::jsonb
        """))

def cargar_empleados():

    try:

        inicializar_permisos_empleados()

        with engine.connect() as conn:

            df = pd.read_sql(
                text("SELECT * FROM empleados_usuarios ORDER BY id"),
                conn
            )

            return df

    except Exception as e:

        print(f"Error cargando empleados: {e}")

        return pd.DataFrame(columns=[
            "id",
            "nombre",
            "correo",
            "celular",
            "direccion",
            "cargo",
            "puede_editar",
            "rol",
            "username",
            "password_hash",
            "permisos_modulos"
        ])


def guardar_empleado(nuevo_empleado):

    inicializar_permisos_empleados()

    permisos = nuevo_empleado.get("permisos_modulos", {})

    with engine.begin() as conn:

        conn.execute(
            text("""
                INSERT INTO empleados_usuarios (
                    id,
                    nombre,
                    correo,
                    celular,
                    direccion,
                    cargo,
                    puede_editar,
                    rol,
                    username,
                    password_hash,
                    permisos_modulos
                )
                VALUES (
                    :id,
                    :nombre,
                    :correo,
                    :celular,
                    :direccion,
                    :cargo,
                    :puede_editar,
                    :rol,
                    :username,
                    :password_hash,
                    CAST(:permisos_modulos AS JSONB)
                )
            """),
            {
                "id": nuevo_empleado["id"],
                "nombre": nuevo_empleado["nombre"],
                "correo": nuevo_empleado.get("correo", ""),
                "celular": nuevo_empleado.get("celular", ""),
                "direccion": nuevo_empleado.get("direccion", ""),
                "cargo": nuevo_empleado.get("cargo", ""),
                "puede_editar": nuevo_empleado.get(
                    "puede_editar", False
                ),
                "rol": nuevo_empleado.get(
                    "rol", "Usuario / Empleado"
                ),
                "username": nuevo_empleado["username"],
                "password_hash": nuevo_empleado["password_hash"],
                "permisos_modulos": json.dumps(permisos)
            }
        )


def verificar_credenciales(username, password):

    df_emp = cargar_empleados()

    if df_emp.empty:
        return None

    usuario = df_emp[
        df_emp["username"].astype(str) == str(username)
    ]

    if usuario.empty:
        return None

    user_data = usuario.iloc[0]

    try:

        hashed_password = str(
            user_data["password_hash"]
        ).encode("utf-8")

        if not bcrypt.checkpw(
            password.encode("utf-8"),
            hashed_password
        ):
            return None

        permisos = user_data.get("permisos_modulos", {})

        if isinstance(permisos, str):
            try:
                permisos = json.loads(permisos)
            except (ValueError, TypeError):
                permisos = {}

        if not isinstance(permisos, dict):
            permisos = {}

        return {
            "id": int(user_data["id"]),
            "nombre": str(user_data["nombre"]),
            "rol": str(user_data["rol"]),
            "username": str(user_data["username"]),
            "puede_editar": bool(user_data["puede_editar"]),
            "correo": str(user_data.get("correo", "")),
            "permisos_modulos": permisos
        }

    except Exception as e:

        print(f"Error verificando credenciales: {e}")

        return None
# --- CAPACITACIÓN POR ID (para la vista pública de registro de asistencia) ---
def obtener_capacitacion_por_id(cap_id):
    df_caps = cargar_capacitaciones()
    if df_caps.empty or 'id' not in df_caps.columns:
        return None
    try:
        cap_id = int(cap_id)
    except (TypeError, ValueError):
        return None
    resultado = df_caps[df_caps['id'] == cap_id]
    if resultado.empty:
        return None
    return resultado.iloc[0]

# --- GESTIÓN DE ASISTENCIA A CAPACITACIONES (registro vía QR / enlace) ---
def cargar_asistencias():
    try:
        with engine.connect() as conn:
            return pd.read_sql(f"SELECT * FROM {TABLA_ASISTENCIAS}", conn)
    except Exception:
        return pd.DataFrame(columns=[
            "id", "capacitacion_id", "capacitacion_nombre", "empleado_nombre",
            "fecha_capacitacion", "asistio", "fecha_registro"
        ])


def guardar_asistencia(registro):

    df_asis = cargar_asistencias()

    if not df_asis.empty:

        mask = (
            (
                df_asis["capacitacion_id"]
                == registro["capacitacion_id"]
            )
            &
            (
                df_asis["empleado_nombre"]
                == registro["empleado_nombre"]
            )
        )

        df_asis = df_asis[~mask]

    df_nuevo = pd.DataFrame([registro])

    df_final = pd.concat(
        [df_asis, df_nuevo],
        ignore_index=True
    )

    with engine.begin() as conn:

        existe = inspect(conn).has_table(
            TABLA_ASISTENCIAS,
            schema="public"
        )

        if not existe:

            df_final.to_sql(
                TABLA_ASISTENCIAS,
                conn,
                if_exists="fail",
                index=False
            )

        else:

            conn.execute(
                text(
                    'DELETE FROM public."asistencias_capacitaciones"'
                )
            )

            df_final.to_sql(
                TABLA_ASISTENCIAS,
                conn,
                if_exists="append",
                index=False
            )




# --- HISTORIAL DE CÓDIGOS QR GENERADOS ---
TABLA_HISTORIAL_QR = "historial_qr"
COLUMNAS_HISTORIAL_QR = [
    "id", "lote_id", "nombre", "tipo", "contenido", "origen",
    "color_qr", "color_fondo", "con_logo", "generado_por", "fecha_generacion",
]

def inicializar_historial_qr():
    """Crea la tabla del historial (y su índice) si todavía no existe."""
    with engine.begin() as conn:
        conn.execute(text(f"""
            CREATE TABLE IF NOT EXISTS {TABLA_HISTORIAL_QR} (
                id SERIAL PRIMARY KEY,
                lote_id VARCHAR(20),
                nombre VARCHAR(200) NOT NULL,
                tipo VARCHAR(50),
                contenido TEXT NOT NULL,
                origen VARCHAR(20) NOT NULL,
                color_qr VARCHAR(7),
                color_fondo VARCHAR(7),
                con_logo BOOLEAN NOT NULL DEFAULT FALSE,
                generado_por VARCHAR(150),
                fecha_generacion TIMESTAMP NOT NULL DEFAULT NOW(),
                imagen BYTEA
            )
        """))
        conn.execute(text(
            f"CREATE INDEX IF NOT EXISTS idx_{TABLA_HISTORIAL_QR}_fecha "
            f"ON {TABLA_HISTORIAL_QR} (fecha_generacion DESC)"
        ))

def _texto_seguro(valor):
    """La conexión usa client_encoding latin1: los caracteres que no existan en latin1
    (p. ej. emojis) se guardan como secuencia escapada en vez de romper el guardado."""
    if valor is None:
        return None
    return str(valor).encode("latin-1", "backslashreplace").decode("latin-1")

def guardar_registros_qr(registros):
    """Inserta uno o varios QR en el historial. Cada registro es un dict con las claves:
    lote_id, nombre, tipo, contenido, origen, color_qr, color_fondo, con_logo,
    generado_por, imagen (bytes PNG)."""
    if not registros:
        return
    registros = [
        {**r, **{c: _texto_seguro(r.get(c)) for c in ("nombre", "tipo", "contenido", "generado_por")}}
        for r in registros
    ]
    with engine.begin() as conn:
        conn.execute(text(f"""
            INSERT INTO {TABLA_HISTORIAL_QR}
                (lote_id, nombre, tipo, contenido, origen, color_qr, color_fondo,
                 con_logo, generado_por, imagen)
            VALUES
                (:lote_id, :nombre, :tipo, :contenido, :origen, :color_qr, :color_fondo,
                 :con_logo, :generado_por, :imagen)
        """), registros)

def cargar_historial_qr(generado_por=None):
    """Devuelve el historial (sin las imágenes, para que cargue rápido).
    Si se pasa generado_por, solo trae los QR de ese usuario."""
    try:
        consulta = f"SELECT {', '.join(COLUMNAS_HISTORIAL_QR)} FROM {TABLA_HISTORIAL_QR}"
        params = {}
        if generado_por:
            consulta += " WHERE generado_por = :generado_por"
            params["generado_por"] = generado_por
        consulta += " ORDER BY fecha_generacion DESC, id DESC"
        with engine.connect() as conn:
            return pd.read_sql(text(consulta), conn, params=params)
    except Exception:
        return pd.DataFrame(columns=COLUMNAS_HISTORIAL_QR)

def obtener_imagen_qr(qr_id):
    """Devuelve los bytes PNG de un QR del historial (o None si no existe)."""
    try:
        with engine.connect() as conn:
            fila = conn.execute(
                text(f"SELECT imagen FROM {TABLA_HISTORIAL_QR} WHERE id = :id"),
                {"id": int(qr_id)},
            ).fetchone()
        return bytes(fila[0]) if fila and fila[0] is not None else None
    except Exception:
        return None

def obtener_imagenes_qr(ids):
    """Devuelve {id: bytes PNG} de varios QR del historial en una sola consulta."""
    ids = [int(i) for i in ids]
    if not ids:
        return {}
    try:
        consulta = text(
            f"SELECT id, imagen FROM {TABLA_HISTORIAL_QR} WHERE id IN :ids"
        ).bindparams(bindparam("ids", expanding=True))
        with engine.connect() as conn:
            filas = conn.execute(consulta, {"ids": ids}).fetchall()
        return {int(f[0]): bytes(f[1]) for f in filas if f[1] is not None}
    except Exception:
        return {}

# ============================================================
# EDICIÓN DE USUARIOS Y PERMISOS
# (pegar al final de utils/data_loader.py)
# ============================================================

def contar_super_admins(excluir_id=None):
    """Cuenta cuántos Super Admin hay (opcionalmente sin contar a uno)."""

    inicializar_permisos_empleados()

    consulta = "SELECT COUNT(*) FROM empleados_usuarios WHERE rol = 'Super Admin'"
    params = {}

    if excluir_id is not None:
        consulta += " AND id <> :excluir_id"
        params["excluir_id"] = int(excluir_id)

    with engine.connect() as conn:
        return int(conn.execute(text(consulta), params).scalar() or 0)


def actualizar_empleado(empleado_id, datos, nuevo_password_hash=None):
    """Actualiza un usuario existente.

    - datos: dict con nombre, correo, celular, direccion, cargo,
      puede_editar, rol, username y permisos_modulos.
    - nuevo_password_hash: si es None, la contraseña NO se modifica.
    Devuelve el número de filas actualizadas.
    """

    inicializar_permisos_empleados()

    sets = [
        "nombre = :nombre",
        "correo = :correo",
        "celular = :celular",
        "direccion = :direccion",
        "cargo = :cargo",
        "puede_editar = :puede_editar",
        "rol = :rol",
        "username = :username",
        "permisos_modulos = CAST(:permisos_modulos AS JSONB)",
    ]

    params = {
        "id": int(empleado_id),
        "nombre": datos["nombre"],
        "correo": datos.get("correo", ""),
        "celular": datos.get("celular", ""),
        "direccion": datos.get("direccion", ""),
        "cargo": datos.get("cargo", ""),
        "puede_editar": bool(datos.get("puede_editar", False)),
        "rol": datos.get("rol", "Usuario / Empleado"),
        "username": datos["username"],
        "permisos_modulos": json.dumps(datos.get("permisos_modulos", {})),
    }

    if nuevo_password_hash:
        sets.append("password_hash = :password_hash")
        params["password_hash"] = nuevo_password_hash

    with engine.begin() as conn:
        resultado = conn.execute(
            text(
                "UPDATE empleados_usuarios SET "
                + ", ".join(sets)
                + " WHERE id = :id"
            ),
            params
        )

    return resultado.rowcount
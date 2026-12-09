
import json
import uuid
from contextvars import ContextVar
from datetime import date, datetime

from sqlalchemy import text, event, inspect

from database.conexion import obtener_motor


# ============================================================
# CONFIGURACIÓN GENERAL
# ============================================================

engine = obtener_motor()

_AUDITORIA_INICIALIZADA = False

_USUARIO_AUDITORIA = ContextVar(
    "usuario_auditoria",
    default={
        "id": None,
        "username": "sistema"
    }
)

TABLA_SESIONES = "auditoria_sesiones"
TABLA_CAMBIOS = "auditoria_cambios"

ESQUEMA = "public"

TABLAS_EXCLUIDAS = {
    TABLA_SESIONES,
    TABLA_CAMBIOS
}


# ============================================================
# IDENTIFICACIÓN DEL USUARIO ACTUAL
# ============================================================

def establecer_usuario(usuario=None):

    usuario = usuario or {}

    contexto = {
        "id": usuario.get("id"),
        "username": str(
            usuario.get("username") or "sistema"
        )
    }

    _USUARIO_AUDITORIA.set(contexto)


def obtener_usuario_contexto():

    return _USUARIO_AUDITORIA.get()


# ============================================================
# PROPAGAR IDENTIDAD DEL USUARIO A POSTGRESQL
# ============================================================

@event.listens_for(engine, "begin")
def establecer_contexto_postgresql(conn):

    usuario = obtener_usuario_contexto()

    conn.execute(
        text("""
            SELECT
                set_config(
                    'app.usuario_id',
                    :usuario_id,
                    true
                ),

                set_config(
                    'app.username',
                    :username,
                    true
                )
        """),
        {
            "usuario_id": str(
                usuario.get("id") or ""
            ),

            "username": str(
                usuario.get("username") or "sistema"
            )
        }
    )


# ============================================================
# NORMALIZAR DATOS JSON
# ============================================================

def _normalizar_json(valor):

    if valor is None:
        return None

    if isinstance(valor, dict):
        return valor

    if isinstance(valor, str):

        try:
            return json.loads(valor)

        except (ValueError, TypeError):
            return valor

    return valor


def _serializar_json(valor):

    return json.dumps(
        valor,
        ensure_ascii=False,
        default=str
    )


# ============================================================
# INICIALIZAR TABLAS Y FUNCIONES DE AUDITORÍA
# ============================================================

def inicializar_auditoria():

    global _AUDITORIA_INICIALIZADA

    if _AUDITORIA_INICIALIZADA:
        return

    with engine.begin() as conn:

        # ----------------------------------------------------
        # TABLA DE SESIONES
        # ----------------------------------------------------

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS public.auditoria_sesiones (

                id VARCHAR(36) PRIMARY KEY,

                usuario_id BIGINT,

                username VARCHAR(150) NOT NULL,

                nombre_usuario VARCHAR(200),

                rol VARCHAR(100),

                fecha_ingreso TIMESTAMP NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                fecha_salida TIMESTAMP,

                ultima_actividad TIMESTAMP NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                estado VARCHAR(50) NOT NULL
                    DEFAULT 'Activa'
            )
        """))

        # ----------------------------------------------------
        # TABLA DE MODIFICACIONES
        # ----------------------------------------------------

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS public.auditoria_cambios (

                id BIGSERIAL PRIMARY KEY,

                usuario_id BIGINT,

                username VARCHAR(150) NOT NULL,

                esquema VARCHAR(100) NOT NULL,

                tabla VARCHAR(150) NOT NULL,

                operacion VARCHAR(20) NOT NULL,

                clave_primaria JSONB,

                datos_anteriores JSONB,

                datos_nuevos JSONB,

                fecha_cambio TIMESTAMP NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                revertido BOOLEAN NOT NULL
                    DEFAULT FALSE,

                fecha_reversion TIMESTAMP,

                revertido_por VARCHAR(150)
            )
        """))

        # ----------------------------------------------------
        # ÍNDICES
        # ----------------------------------------------------

        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS
            idx_auditoria_cambios_fecha

            ON public.auditoria_cambios (
                fecha_cambio DESC
            )
        """))

        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS
            idx_auditoria_cambios_usuario

            ON public.auditoria_cambios (
                username
            )
        """))

        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS
            idx_auditoria_cambios_tabla

            ON public.auditoria_cambios (
                tabla
            )
        """))

        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS
            idx_auditoria_sesiones_usuario

            ON public.auditoria_sesiones (
                username
            )
        """))

        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS
            idx_auditoria_sesiones_fecha

            ON public.auditoria_sesiones (
                fecha_ingreso DESC
            )
        """))

        # ----------------------------------------------------
        # FUNCIÓN PRINCIPAL DE AUDITORÍA EN POSTGRESQL
        # ----------------------------------------------------

        conn.execute(text("""
            CREATE OR REPLACE FUNCTION
            public.fn_auditoria_registro()

            RETURNS TRIGGER

            LANGUAGE plpgsql

            AS $$

            DECLARE

                v_anterior JSONB;
                v_nuevo JSONB;
                v_fila JSONB;
                v_pk JSONB;

                v_usuario_id BIGINT;
                v_username VARCHAR(150);

            BEGIN

                -- Determinar los datos afectados.

                IF TG_OP = 'INSERT' THEN

                    v_nuevo := to_jsonb(NEW);
                    v_fila := v_nuevo;

                ELSIF TG_OP = 'UPDATE' THEN

                    v_anterior := to_jsonb(OLD);
                    v_nuevo := to_jsonb(NEW);
                    v_fila := v_nuevo;

                ELSIF TG_OP = 'DELETE' THEN

                    v_anterior := to_jsonb(OLD);
                    v_fila := v_anterior;

                END IF;

                -- Obtener la llave primaria.
                -- Soporta llaves simples y compuestas.

                SELECT jsonb_object_agg(
                    a.attname,
                    v_fila -> a.attname
                )

                INTO v_pk

                FROM pg_index i

                JOIN pg_attribute a

                    ON a.attrelid = i.indrelid

                    AND a.attnum = ANY(i.indkey)

                WHERE i.indrelid = TG_RELID

                    AND i.indisprimary;

                -- Obtener el ID del usuario.

                BEGIN

                    v_usuario_id := NULLIF(
                        current_setting(
                            'app.usuario_id',
                            true
                        ),
                        ''
                    )::BIGINT;

                EXCEPTION WHEN OTHERS THEN

                    v_usuario_id := NULL;

                END;

                -- Obtener el nombre del usuario.

                v_username := COALESCE(

                    NULLIF(
                        current_setting(
                            'app.username',
                            true
                        ),
                        ''
                    ),

                    'sistema'

                );

                -- Registrar el movimiento.

                INSERT INTO public.auditoria_cambios (

                    usuario_id,
                    username,
                    esquema,
                    tabla,
                    operacion,
                    clave_primaria,
                    datos_anteriores,
                    datos_nuevos

                )

                VALUES (

                    v_usuario_id,
                    v_username,
                    TG_TABLE_SCHEMA,
                    TG_TABLE_NAME,
                    TG_OP,
                    COALESCE(v_pk, '{}'::JSONB),
                    v_anterior,
                    v_nuevo

                );

                IF TG_OP = 'DELETE' THEN

                    RETURN OLD;

                END IF;

                RETURN NEW;

            END;

            $$
        """))

        # ----------------------------------------------------
        # INSTALAR TRIGGERS EN TODAS LAS TABLAS EXISTENTES
        # ----------------------------------------------------

        tablas = conn.execute(text("""
            SELECT
                schemaname,
                tablename

            FROM pg_tables

            WHERE schemaname = 'public'

            AND tablename NOT IN (
                'auditoria_cambios',
                'auditoria_sesiones'
            )
        """)).mappings().all()

        preparador = engine.dialect.identifier_preparer

        for fila in tablas:

            esquema = fila["schemaname"]
            tabla = fila["tablename"]

            qtabla = (
                preparador.quote_schema(esquema)
                + "."
                + preparador.quote(tabla)
            )

            conn.execute(text(f"""
                DROP TRIGGER IF EXISTS
                trg_auditoria_registro

                ON {qtabla}
            """))

            conn.execute(text(f"""
                CREATE TRIGGER trg_auditoria_registro

                AFTER INSERT OR UPDATE OR DELETE

                ON {qtabla}

                FOR EACH ROW

                EXECUTE FUNCTION
                public.fn_auditoria_registro()
            """))

    _AUDITORIA_INICIALIZADA = True


# ============================================================
# INSTALAR TRIGGER EN UNA TABLA NUEVA
# ============================================================

def instalar_trigger_tabla(tabla):

    if tabla in TABLAS_EXCLUIDAS:
        return

    inspector = inspect(engine)

    tablas = inspector.get_table_names(
        schema=ESQUEMA
    )

    if tabla not in tablas:
        raise ValueError(
            f"La tabla {tabla} no existe en PostgreSQL."
        )

    with engine.begin() as conn:

        conn.execute(text("""
            SELECT public.fn_auditoria_registro()
            WHERE FALSE
        """)) if False else None

        preparador = engine.dialect.identifier_preparer

        qtabla = (
            preparador.quote_schema(ESQUEMA)
            + "."
            + preparador.quote(tabla)
        )

        conn.execute(text(f"""
            DROP TRIGGER IF EXISTS
            trg_auditoria_registro

            ON {qtabla}
        """))

        conn.execute(text(f"""
            CREATE TRIGGER trg_auditoria_registro

            AFTER INSERT OR UPDATE OR DELETE

            ON {qtabla}

            FOR EACH ROW

            EXECUTE FUNCTION
            public.fn_auditoria_registro()
        """))


# ============================================================
# OBTENER TABLAS AUDITABLES
# ============================================================

def obtener_tablas_auditables():

    inspector = inspect(engine)

    tablas = inspector.get_table_names(
        schema=ESQUEMA
    )

    return sorted([
        tabla
        for tabla in tablas
        if tabla not in TABLAS_EXCLUIDAS
    ])


# ============================================================
# REGISTRAR INICIO DE SESIÓN
# ============================================================

def registrar_inicio_sesion(usuario):

    usuario = usuario or {}

    establecer_usuario(usuario)

    session_id = str(uuid.uuid4())

    with engine.begin() as conn:

        # Cerrar sesiones abandonadas.

        conn.execute(text("""
            UPDATE public.auditoria_sesiones

            SET

                fecha_salida = ultima_actividad,

                estado = 'Cerrada por inactividad'

            WHERE estado = 'Activa'

            AND ultima_actividad <
                NOW() - INTERVAL '20 minutes'
        """))

        conn.execute(
            text("""
                INSERT INTO public.auditoria_sesiones (

                    id,
                    usuario_id,
                    username,
                    nombre_usuario,
                    rol,
                    fecha_ingreso,
                    ultima_actividad,
                    estado

                )

                VALUES (

                    :id,
                    :usuario_id,
                    :username,
                    :nombre,
                    :rol,
                    NOW(),
                    NOW(),
                    'Activa'

                )
            """),
            {
                "id": session_id,

                "usuario_id": usuario.get("id"),

                "username": usuario.get(
                    "username",
                    "desconocido"
                ),

                "nombre": usuario.get(
                    "nombre"
                ),

                "rol": usuario.get(
                    "rol"
                )
            }
        )

    return session_id


# ============================================================
# ACTUALIZAR ACTIVIDAD DE LA SESIÓN
# ============================================================

def actualizar_actividad(session_id):

    if not session_id:
        return

    with engine.begin() as conn:

        # Detectar sesiones abandonadas.

        conn.execute(text("""
            UPDATE public.auditoria_sesiones

            SET

                fecha_salida = ultima_actividad,

                estado = 'Cerrada por inactividad'

            WHERE estado = 'Activa'

            AND ultima_actividad <
                NOW() - INTERVAL '20 minutes'
        """))

        # Actualizar la sesión actual.

        conn.execute(
            text("""
                UPDATE public.auditoria_sesiones

                SET ultima_actividad = NOW()

                WHERE id = :id

                AND estado = 'Activa'
            """),
            {
                "id": session_id
            }
        )


# ============================================================
# REGISTRAR CIERRE DE SESIÓN
# ============================================================

def registrar_cierre_sesion(session_id):

    if not session_id:
        return

    with engine.begin() as conn:

        conn.execute(
            text("""
                UPDATE public.auditoria_sesiones

                SET

                    fecha_salida = NOW(),

                    ultima_actividad = NOW(),

                    estado = 'Cerrada'

                WHERE id = :id

                AND estado = 'Activa'
            """),
            {
                "id": session_id
            }
        )


# ============================================================
# CONSULTAR SESIONES
# ============================================================

def obtener_sesiones(
    username=None,
    fecha_inicio=None,
    fecha_fin=None
):

    filtros = []
    params = {}

    if username:

        filtros.append(
            "username = :username"
        )

        params["username"] = username

    if fecha_inicio:

        filtros.append(
            "fecha_ingreso >= :fecha_inicio"
        )

        params["fecha_inicio"] = fecha_inicio

    if fecha_fin:

        filtros.append("""
            fecha_ingreso <
            CAST(:fecha_fin AS DATE) + INTERVAL '1 day'
        """)

        params["fecha_fin"] = fecha_fin

    where = (
        "WHERE " + " AND ".join(filtros)
        if filtros else ""
    )

    consulta = f"""
        SELECT

            id,
            usuario_id,
            username,
            nombre_usuario,
            rol,
            fecha_ingreso,
            fecha_salida,
            ultima_actividad,
            estado,

            EXTRACT(
                EPOCH FROM (
                    COALESCE(
                        fecha_salida,
                        ultima_actividad
                    ) - fecha_ingreso
                )
            ) AS duracion_segundos

        FROM public.auditoria_sesiones

        {where}

        ORDER BY fecha_ingreso DESC
    """

    with engine.connect() as conn:

        resultado = conn.execute(
            text(consulta),
            params
        )

        return resultado.mappings().all()


# ============================================================
# CONSULTAR HISTORIAL DE MODIFICACIONES
# ============================================================

def obtener_cambios(
    username=None,
    tabla=None,
    operacion=None,
    fecha_inicio=None,
    fecha_fin=None
):

    filtros = []
    params = {}

    if username:

        filtros.append(
            "username = :username"
        )

        params["username"] = username

    if tabla:

        filtros.append(
            "tabla = :tabla"
        )

        params["tabla"] = tabla

    if operacion:

        filtros.append(
            "operacion = :operacion"
        )

        params["operacion"] = operacion.upper()

    if fecha_inicio:

        filtros.append(
            "fecha_cambio >= :fecha_inicio"
        )

        params["fecha_inicio"] = fecha_inicio

    if fecha_fin:

        filtros.append("""
            fecha_cambio <
            CAST(:fecha_fin AS DATE) + INTERVAL '1 day'
        """)

        params["fecha_fin"] = fecha_fin

    where = (
        "WHERE " + " AND ".join(filtros)
        if filtros else ""
    )

    consulta = f"""
        SELECT

            id,
            usuario_id,
            username,
            esquema,
            tabla,
            operacion,
            clave_primaria,
            datos_anteriores,
            datos_nuevos,
            fecha_cambio,
            revertido,
            fecha_reversion,
            revertido_por

        FROM public.auditoria_cambios

        {where}

        ORDER BY fecha_cambio DESC, id DESC

        LIMIT 3000
    """

    with engine.connect() as conn:

        resultado = conn.execute(
            text(consulta),
            params
        )

        return resultado.mappings().all()


# ============================================================
# OBTENER DETALLE DE UN CAMBIO
# ============================================================

def obtener_cambio_por_id(cambio_id):

    with engine.connect() as conn:

        resultado = conn.execute(
            text("""
                SELECT *

                FROM public.auditoria_cambios

                WHERE id = :id
            """),
            {
                "id": int(cambio_id)
            }
        )

        return resultado.mappings().first()


# ============================================================
# REVERTIR CAMBIOS
# ============================================================

def revertir_cambio(
    cambio_id,
    usuario_superadmin
):

    usuario_superadmin = usuario_superadmin or {}

    username = str(
        usuario_superadmin.get(
            "username",
            ""
        )
    ).lower()

    rol = usuario_superadmin.get("rol")

    # --------------------------------------------------------
    # VALIDACIÓN DEL SUPERADMINISTRADOR
    # --------------------------------------------------------

    if username != "superadmin" or rol != "Super Admin":

        raise PermissionError(
            "Solo el usuario superadmin puede revertir cambios."
        )

    establecer_usuario(usuario_superadmin)

    cambio_id = int(cambio_id)

    # --------------------------------------------------------
    # INICIAR TRANSACCIÓN
    # --------------------------------------------------------

    with engine.begin() as conn:

        cambio = conn.execute(
            text("""
                SELECT *

                FROM public.auditoria_cambios

                WHERE id = :id

                FOR UPDATE
            """),
            {
                "id": cambio_id
            }
        ).mappings().first()

        if not cambio:

            raise ValueError(
                "El movimiento seleccionado no existe."
            )

        if cambio["revertido"]:

            raise ValueError(
                "Este movimiento ya fue revertido."
            )

        esquema = cambio["esquema"]
        tabla = cambio["tabla"]
        operacion = cambio["operacion"]

        # ----------------------------------------------------
        # VALIDAR TABLA
        # ----------------------------------------------------

        if esquema != ESQUEMA:

            raise ValueError(
                "Solo se permiten restauraciones del esquema public."
            )

        if tabla in TABLAS_EXCLUIDAS:

            raise ValueError(
                "No se permite modificar las tablas de auditoría."
            )

        inspector = inspect(conn)

        tablas_existentes = inspector.get_table_names(
            schema=ESQUEMA
        )

        if tabla not in tablas_existentes:

            raise ValueError(
                "La tabla original ya no existe."
            )

        # ----------------------------------------------------
        # OBTENER ESTRUCTURA DE LA TABLA
        # ----------------------------------------------------

        columnas_info = inspector.get_columns(
            tabla,
            schema=ESQUEMA
        )

        claves = inspector.get_pk_constraint(
            tabla,
            schema=ESQUEMA
        ).get("constrained_columns") or []

        if not claves:

            raise ValueError(
                "No se puede revertir una tabla sin llave primaria."
            )

        columnas = [
            columna["name"]
            for columna in columnas_info
        ]

        columnas_insertables = [
            columna["name"]

            for columna in columnas_info

            if not columna.get("computed")
            and not columna.get("identity")
        ]

        columnas_actualizables = [
            columna

            for columna in columnas_insertables

            if columna not in claves
        ]

        # ----------------------------------------------------
        # VALIDAR INFORMACIÓN DEL MOVIMIENTO
        # ----------------------------------------------------

        clave_primaria = _normalizar_json(
            cambio["clave_primaria"]
        )

        anterior = _normalizar_json(
            cambio["datos_anteriores"]
        )

        nuevo = _normalizar_json(
            cambio["datos_nuevos"]
        )

        if not isinstance(clave_primaria, dict) or not clave_primaria:

            raise ValueError(
                "El movimiento no contiene una llave primaria válida."
            )

        for clave in claves:

            if clave not in clave_primaria:

                raise ValueError(
                    f"Falta la llave primaria: {clave}"
                )

        preparador = engine.dialect.identifier_preparer

        qtabla = (
            preparador.quote_schema(esquema)
            + "."
            + preparador.quote(tabla)
        )

        tipo_tabla = (
            preparador.quote_schema(esquema)
            + "."
            + preparador.quote(tabla)
        )

        # Condición para localizar el registro.
        condicion_pk = " AND ".join(
            f't.{preparador.quote(clave)} '
            f'IS NOT DISTINCT FROM src.{preparador.quote(clave)}'

            for clave in claves
        )

        # ----------------------------------------------------
        # OPERACIÓN INSERT
        # ----------------------------------------------------
        # El cambio original creó un registro.
        # La reversión elimina ese registro.
        # ----------------------------------------------------

        if operacion == "INSERT":

            if not isinstance(nuevo, dict):

                raise ValueError(
                    "No existe una copia del registro creado."
                )

            resultado = conn.execute(
                text(f"""
                    DELETE FROM {qtabla} AS t

                    USING jsonb_populate_record(
                        NULL::{tipo_tabla},
                        CAST(:payload AS JSONB)
                    ) AS src

                    WHERE {condicion_pk}

                    AND to_jsonb(t) =
                        CAST(:payload AS JSONB)
                """),
                {
                    "payload": _serializar_json(nuevo)
                }
            )

            if resultado.rowcount != 1:

                raise ValueError(
                    "No se pudo eliminar el registro. "
                    "Puede haber sido modificado posteriormente "
                    "o ya no existir."
                )

        # ----------------------------------------------------
        # OPERACIÓN UPDATE
        # ----------------------------------------------------
        # El cambio original modificó un registro.
        # La reversión restaura los datos anteriores.
        # ----------------------------------------------------

        elif operacion == "UPDATE":

            if not isinstance(anterior, dict):

                raise ValueError(
                    "No existe una copia anterior para restaurar."
                )

            if not isinstance(nuevo, dict):

                raise ValueError(
                    "No existe una copia posterior para validar."
                )

            if not columnas_actualizables:

                raise ValueError(
                    "No existen columnas que puedan restaurarse."
                )

            asignaciones = ", ".join(
                f'{preparador.quote(columna)} = '
                f'src.{preparador.quote(columna)}'

                for columna in columnas_actualizables
            )

            resultado = conn.execute(
                text(f"""
                    UPDATE {qtabla} AS t

                    SET {asignaciones}

                    FROM jsonb_populate_record(
                        NULL::{tipo_tabla},
                        CAST(:payload AS JSONB)
                    ) AS src

                    WHERE {condicion_pk}

                    AND to_jsonb(t) =
                        CAST(:esperado AS JSONB)
                """),
                {
                    "payload": _serializar_json(anterior),

                    "esperado": _serializar_json(nuevo)
                }
            )

            if resultado.rowcount != 1:

                raise ValueError(
                    "No se pudo restaurar el registro. "
                    "El registro pudo haber recibido otras "
                    "modificaciones después del cambio seleccionado."
                )

        # ----------------------------------------------------
        # OPERACIÓN DELETE
        # ----------------------------------------------------
        # El cambio original eliminó un registro.
        # La reversión recupera los datos anteriores.
        # ----------------------------------------------------

        elif operacion == "DELETE":

            if not isinstance(anterior, dict):

                raise ValueError(
                    "No existe una copia del registro eliminado."
                )

            columnas_sql = ", ".join(
                preparador.quote(columna)

                for columna in columnas_insertables
            )

            resultado = conn.execute(
                text(f"""
                    INSERT INTO {qtabla} (

                        {columnas_sql}

                    )

                    OVERRIDING SYSTEM VALUE

                    SELECT

                        {columnas_sql}

                    FROM jsonb_populate_record(
                        NULL::{tipo_tabla},
                        CAST(:payload AS JSONB)
                    )
                """),
                {
                    "payload": _serializar_json(anterior)
                }
            )

            if resultado.rowcount != 1:

                raise ValueError(
                    "No fue posible recuperar el registro eliminado."
                )

        else:

            raise ValueError(
                f"Operación no soportada: {operacion}"
            )

        # ----------------------------------------------------
        # MARCAR EL CAMBIO COMO REVERTIDO
        # ----------------------------------------------------

        conn.execute(
            text("""
                UPDATE public.auditoria_cambios

                SET

                    revertido = TRUE,

                    fecha_reversion = NOW(),

                    revertido_por = :usuario

                WHERE id = :id

                AND revertido = FALSE
            """),
            {
                "id": cambio_id,
                "usuario": username
            }
        )

    return True


# ============================================================
# CERRAR SESIONES ABANDONADAS
# ============================================================

def cerrar_sesiones_inactivas(minutos=20):

    minutos = max(1, int(minutos))

    with engine.begin() as conn:

        resultado = conn.execute(
            text("""
                UPDATE public.auditoria_sesiones

                SET

                    fecha_salida = ultima_actividad,

                    estado = 'Cerrada por inactividad'

                WHERE estado = 'Activa'

                AND ultima_actividad <
                    NOW() - (:minutos * INTERVAL '1 minute')
            """),
            {
                "minutos": minutos
            }
        )

        return resultado.rowcount

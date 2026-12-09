import json

import pandas as pd
from sqlalchemy import text

from database.conexion import obtener_motor


engine = obtener_motor()

TABLA_ACCIONES = "acciones_riesgo"


# ============================================================
# ESTADOS
# ============================================================

ESTADO_SUGERIDA = "Sugerida"
ESTADO_PENDIENTE = "Pendiente de programar"
ESTADO_PROGRAMADA = "Programada"
ESTADO_REALIZADA = "Realizada"
ESTADO_DESCARTADA = "Descartada"


# ============================================================
# INICIALIZAR TABLA
# ============================================================

def inicializar_tabla_acciones():

    with engine.begin() as conn:

        conn.execute(
            text(
                f"""
                CREATE TABLE IF NOT EXISTS {TABLA_ACCIONES} (

                    id SERIAL PRIMARY KEY,

                    riesgo_ref VARCHAR(120) NOT NULL,

                    riesgo_texto TEXT,

                    nivel VARCHAR(120),

                    categoria VARCHAR(80),

                    tipo VARCHAR(30) NOT NULL,

                    tema VARCHAR(300) NOT NULL,

                    justificacion TEXT,

                    detalle JSONB DEFAULT '{{}}'::jsonb,

                    estado VARCHAR(40)
                    DEFAULT 'Sugerida',

                    capacitacion_id BIGINT,

                    creado_por VARCHAR(150),

                    fecha_creacion TIMESTAMP
                    DEFAULT NOW()
                )
                """
            )
        )

        conn.execute(
            text(
                f"""
                CREATE INDEX IF NOT EXISTS
                idx_{TABLA_ACCIONES}_ref

                ON {TABLA_ACCIONES}
                (riesgo_ref)
                """
            )
        )


# ============================================================
# CREAR ACCIÓN
# ============================================================

def crear_accion(accion):

    """
    Crea una acción de mitigación.

    IMPORTANTE:
    No permite crear otra acción activa para
    el mismo riesgo.

    Un riesgo puede volver a utilizarse solamente
    si su acción anterior fue DESCARTADA.
    """

    inicializar_tabla_acciones()

    riesgo_ref = str(
        accion["riesgo_ref"]
    ).strip()

    # --------------------------------------------------------
    # BLOQUEAR DUPLICADOS
    # --------------------------------------------------------

    existente = obtener_accion_activa_por_riesgo(
        riesgo_ref
    )

    if existente:

        raise ValueError(
            "Este riesgo ya tiene una acción generada "
            f"(#{existente['id']}) de tipo "
            f"«{existente['tipo']}» con el tema "
            f"«{existente['tema']}». "
            "No es posible generar otra acción para "
            "el mismo riesgo mientras la anterior "
            "permanezca activa."
        )

    # --------------------------------------------------------
    # INSERTAR
    # --------------------------------------------------------

    with engine.begin() as conn:

        fila = conn.execute(

            text(
                f"""
                INSERT INTO {TABLA_ACCIONES}
                (
                    riesgo_ref,
                    riesgo_texto,
                    nivel,
                    categoria,
                    tipo,
                    tema,
                    justificacion,
                    detalle,
                    estado,
                    creado_por
                )

                VALUES
                (
                    :riesgo_ref,
                    :riesgo_texto,
                    :nivel,
                    :categoria,
                    :tipo,
                    :tema,
                    :justificacion,
                    CAST(:detalle AS JSONB),
                    :estado,
                    :creado_por
                )

                RETURNING id
                """
            ),

            {

                "riesgo_ref":
                    riesgo_ref,

                "riesgo_texto":
                    accion.get(
                        "riesgo_texto",
                        ""
                    ),

                "nivel":
                    accion.get(
                        "nivel",
                        ""
                    ),

                "categoria":
                    accion.get(
                        "categoria",
                        ""
                    ),

                "tipo":
                    accion["tipo"],

                "tema":
                    accion["tema"],

                "justificacion":
                    accion.get(
                        "justificacion",
                        ""
                    ),

                "detalle":
                    json.dumps(
                        accion.get(
                            "detalle",
                            {}
                        ),
                        ensure_ascii=False
                    ),

                "estado":
                    accion.get(
                        "estado",
                        ESTADO_SUGERIDA
                    ),

                "creado_por":
                    accion.get(
                        "creado_por",
                        ""
                    ),
            }

        ).fetchone()

    return int(
        fila[0]
    )


# ============================================================
# LISTAR TODAS LAS ACCIONES
# ============================================================

def listar_acciones():

    try:

        with engine.connect() as conn:

            return pd.read_sql(

                text(
                    f"""
                    SELECT *
                    FROM {TABLA_ACCIONES}
                    ORDER BY id DESC
                    """
                ),

                conn

            )

    except Exception:

        return pd.DataFrame()


# ============================================================
# OBTENER ACCIÓN ACTIVA POR RIESGO
# ============================================================

def obtener_accion_activa_por_riesgo(
    riesgo_ref
):
    """
    Devuelve la acción activa de un riesgo.

    Una acción DESCARTADA no cuenta como activa.
    """

    try:

        with engine.connect() as conn:

            fila = conn.execute(

                text(
                    f"""
                    SELECT
                        id,
                        riesgo_ref,
                        tipo,
                        tema,
                        estado,
                        capacitacion_id,
                        creado_por,
                        fecha_creacion

                    FROM {TABLA_ACCIONES}

                    WHERE riesgo_ref = :riesgo_ref

                    AND estado <> :descartada

                    ORDER BY id DESC

                    LIMIT 1
                    """
                ),

                {

                    "riesgo_ref":
                        str(
                            riesgo_ref
                        ),

                    "descartada":
                        ESTADO_DESCARTADA,
                }

            ).mappings().first()

            if fila:

                return dict(
                    fila
                )

    except Exception as error:

        print(
            "Error consultando acción "
            f"activa del riesgo: {error}"
        )

    return None


# ============================================================
# VERIFICAR SI UN RIESGO YA TIENE ACCIÓN
# ============================================================

def riesgo_tiene_accion_activa(
    riesgo_ref
):
    """
    True si el riesgo ya tiene una acción
    que no está descartada.
    """

    return (
        obtener_accion_activa_por_riesgo(
            riesgo_ref
        )
        is not None
    )


# ============================================================
# OBTENER INFORMACIÓN DE TODOS LOS RIESGOS
# ============================================================

def mapa_acciones_por_riesgo():

    """
    Devuelve un diccionario:

        {
            "R01": {
                ...
            },
            "R02": {
                ...
            }
        }

    Solamente incluye acciones activas.
    """

    resultado = {}

    try:

        with engine.connect() as conn:

            filas = conn.execute(

                text(
                    f"""
                    SELECT
                        id,
                        riesgo_ref,
                        tipo,
                        tema,
                        estado,
                        capacitacion_id,
                        creado_por,
                        fecha_creacion

                    FROM {TABLA_ACCIONES}

                    WHERE estado <> :descartada

                    ORDER BY id DESC
                    """
                ),

                {
                    "descartada":
                        ESTADO_DESCARTADA
                }

            ).mappings().all()

            for fila in filas:

                ref = str(
                    fila["riesgo_ref"]
                ).strip()

                # Si existen varias por alguna razón,
                # conservar la más reciente.

                if ref not in resultado:

                    resultado[ref] = dict(
                        fila
                    )

    except Exception as error:

        print(
            "Error creando mapa de acciones: "
            f"{error}"
        )

    return resultado


# ============================================================
# REFERENCIAS CON ACCIÓN ACTIVA
# ============================================================

def refs_con_accion_activa():

    return set(
        mapa_acciones_por_riesgo().keys()
    )


# ============================================================
# ACTUALIZAR ESTADO
# ============================================================

def actualizar_estado(
    accion_id,
    estado
):

    with engine.begin() as conn:

        conn.execute(

            text(
                f"""
                UPDATE {TABLA_ACCIONES}

                SET estado = :e

                WHERE id = :id
                """
            ),

            {

                "e":
                    estado,

                "id":
                    int(
                        accion_id
                    ),
            }
        )


# ============================================================
# VINCULAR CAPACITACIÓN
# ============================================================

def vincular_capacitacion(
    accion_id,
    capacitacion_id
):

    with engine.begin() as conn:

        conn.execute(

            text(
                f"""
                UPDATE {TABLA_ACCIONES}

                SET capacitacion_id = :c

                WHERE id = :id
                """
            ),

            {

                "c":
                    int(
                        capacitacion_id
                    ),

                "id":
                    int(
                        accion_id
                    ),
            }
        )


# ============================================================
# CAMBIAR ESTADO DESDE CAPACITACIÓN
# ============================================================

def cambiar_estado_por_capacitacion(
    capacitacion_id,
    estado
):

    with engine.begin() as conn:

        conn.execute(

            text(
                f"""
                UPDATE {TABLA_ACCIONES}

                SET estado = :e

                WHERE capacitacion_id = :c
                """
            ),

            {

                "e":
                    estado,

                "c":
                    int(
                        capacitacion_id
                    ),
            }
        )
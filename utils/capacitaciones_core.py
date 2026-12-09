import os
import re

from sqlalchemy import inspect, text

from database.conexion import obtener_motor

from database.agente_riesgos_db import (
    cambiar_estado_por_capacitacion,
    ESTADO_PROGRAMADA as ACCION_PROGRAMADA,
    ESTADO_DESCARTADA as ACCION_DESCARTADA,
)

from utils.data_loader import (
    cargar_capacitaciones,
    guardar_capacitacion,
    TABLA_CAPACITACIONES,
)

from database.plan_anual_db import (
    inicializar_tablas_plan,
    registrar_capacitacion_en_plan,
)


engine = obtener_motor()


# ============================================================
# CONFIGURACIÓN
# ============================================================

# Cambia esta URL cuando publiques el sistema en el servidor.
BASE_URL = "http://localhost:8501"


MATERIALES_DIR = os.path.join(
    os.path.dirname(
        os.path.dirname(
            os.path.abspath(__file__)
        )
    ),
    "materiales"
)


ESTADO_PENDIENTE = "Pendiente de programar"

ESTADO_PROGRAMADA = "Programada"


COLUMNAS_EXTRA = {
    "estado": "TEXT",
    "origen_riesgo": "TEXT",
    "accion_id": "BIGINT",
}


# ============================================================
# ASEGURAR COLUMNAS
# ============================================================

def asegurar_columnas():
    """
    Agrega las columnas nuevas de capacitaciones
    si todavía no existen.
    """

    try:

        if not inspect(
            engine
        ).has_table(
            TABLA_CAPACITACIONES
        ):

            return

        with engine.begin() as conn:

            for columna, tipo in (
                COLUMNAS_EXTRA.items()
            ):

                conn.execute(
                    text(
                        f"""
                        ALTER TABLE {TABLA_CAPACITACIONES}
                        ADD COLUMN IF NOT EXISTS
                        {columna} {tipo}
                        """
                    )
                )

    except Exception as error:

        print(
            "No se pudieron asegurar "
            f"columnas de capacitaciones: {error}"
        )


# ============================================================
# GUARDAR MATERIAL
# ============================================================

def guardar_material(
    nombre_original,
    contenido,
    id_cap
):
    """
    Guarda el material asociado
    a una capacitación.
    """

    os.makedirs(
        MATERIALES_DIR,
        exist_ok=True
    )

    limpio = re.sub(
        r"[^A-Za-z0-9._-]",
        "_",
        str(nombre_original)
    )

    guardado = (
        f"{id_cap}_{limpio}"
    )

    ruta = os.path.join(
        MATERIALES_DIR,
        guardado
    )

    with open(
        ruta,
        "wb"
    ) as archivo:

        archivo.write(
            contenido
        )

    return guardado


# ============================================================
# OBTENER RUTA DEL MATERIAL
# ============================================================

def ruta_material(
    nombre_guardado
):
    """
    Devuelve la ruta física
    del material.
    """

    if (
        isinstance(
            nombre_guardado,
            str
        )
        and
        nombre_guardado.strip()
    ):

        ruta = os.path.join(
            MATERIALES_DIR,
            nombre_guardado
        )

        if os.path.exists(
            ruta
        ):

            return ruta

    return None


# ============================================================
# GENERAR ID
# ============================================================

def siguiente_id():

    df = cargar_capacitaciones()

    if (
        df.empty
        or
        "id" not in df.columns
    ):

        return 1

    return (
        int(
            df["id"].max()
        )
        + 1
    )


# ============================================================
# ENLACE DE ASISTENCIA
# ============================================================

def link_asistencia(
    cap_id
):
    return (
        f"{BASE_URL}/"
        f"?view=asistencia"
        f"&id={cap_id}"
    )


# ============================================================
# CREAR CAPACITACIÓN PENDIENTE
# ============================================================

def crear_capacitacion_pendiente(
    cap_id,
    nombre,
    nombre_archivo,
    contenido_pptx,
    accion_id=None,
    origen=""
):
    """
    Crea una capacitación generada por el agente.

    MUY IMPORTANTE:

    Esta función NO asigna fecha.
    Esta función NO asigna hora.
    Esta función NO asigna empleados.
    Esta función NO registra nada en el Plan Anual.

    Solamente crea el registro pendiente.

    La programación real se hace posteriormente
    desde el módulo de Capacitaciones.
    """

    asegurar_columnas()

    material_guardado = guardar_material(
        nombre_archivo,
        contenido_pptx,
        cap_id
    )

    cap = {

        "id":
            int(cap_id),

        "nombre":
            nombre,

        "empleados":
            "",

        "fecha_inicio":
            "",

        "hora_inicio":
            "",

        "fecha_fin":
            "",

        "hora_fin":
            "",

        "link_asistencia":
            link_asistencia(
                cap_id
            ),

        "material_nombre":
            nombre_archivo,

        "material_ruta":
            material_guardado,

        "estado":
            ESTADO_PENDIENTE,

        "origen_riesgo":
            origen,

        "accion_id":
            (
                int(accion_id)
                if accion_id is not None
                else None
            ),
    }

    guardar_capacitacion(
        cap
    )

    return cap


# ============================================================
# PROGRAMAR CAPACITACIÓN
# ============================================================

def programar_capacitacion(
    cap_id,
    empleados,
    fecha_inicio,
    hora_inicio,
    fecha_fin,
    hora_fin
):
    """
    Programa una capacitación previamente generada
    por el agente.

    IMPORTANTE:

    Esta función SOLO debe ejecutarse cuando el usuario
    haya presionado manualmente "Programar capacitación".

    Flujo:

        Pendiente
             ↓
        Usuario selecciona
        empleados + fecha + hora
             ↓
        Programar capacitación
             ↓
        Estado = Programada
             ↓
        Registrar automáticamente
        en Plan Anual de Trabajo
    """

    # ========================================================
    # VALIDACIONES
    # ========================================================

    if not empleados:

        raise ValueError(
            "Debes seleccionar al menos un empleado."
        )

    if fecha_inicio is None:

        raise ValueError(
            "Debes seleccionar la fecha de inicio."
        )

    if fecha_fin is None:

        raise ValueError(
            "Debes seleccionar la fecha de finalización."
        )

    if hora_inicio is None:

        raise ValueError(
            "Debes seleccionar la hora de inicio."
        )

    if hora_fin is None:

        raise ValueError(
            "Debes seleccionar la hora de finalización."
        )

    # ========================================================
    # VALIDAR FECHA/HORA
    # ========================================================

    from datetime import datetime

    inicio = datetime.combine(
        fecha_inicio,
        hora_inicio
    )

    fin = datetime.combine(
        fecha_fin,
        hora_fin
    )

    if fin <= inicio:

        raise ValueError(
            "La fecha y hora de finalización "
            "deben ser posteriores al inicio."
        )

    # ========================================================
    # VALIDAR AÑO DEL PLAN
    # ========================================================

    if fecha_inicio.year not in (2026, 2027):

        raise ValueError(
            "Por ahora solo se pueden programar capacitaciones "
            "para los planes anuales 2026 y 2027."
        )

    if fecha_fin.year != fecha_inicio.year:

        raise ValueError(
            "La capacitación debe iniciar y finalizar "
            "dentro del mismo año (2026 o 2027)."
        )

    # ========================================================
    # ASEGURAR ESTRUCTURAS
    # ========================================================

    asegurar_columnas()

    inicializar_tablas_plan(fecha_inicio.year)

    # ========================================================
    # TRANSACCIÓN
    # ========================================================

    with engine.begin() as conn:

        # ----------------------------------------------------
        # 1. ACTUALIZAR CAPACITACIÓN
        # ----------------------------------------------------

        resultado = conn.execute(

            text(
                f"""
                UPDATE {TABLA_CAPACITACIONES}

                SET
                    empleados = :empleados,
                    fecha_inicio = :fecha_inicio,
                    hora_inicio = :hora_inicio,
                    fecha_fin = :fecha_fin,
                    hora_fin = :hora_fin,
                    estado = :estado

                WHERE id = :id

                AND estado = :pendiente
                """
            ),

            {

                "empleados":
                    ", ".join(
                        map(
                            str,
                            empleados
                        )
                    ),

                "fecha_inicio":
                    fecha_inicio.strftime(
                        "%Y-%m-%d"
                    ),

                "hora_inicio":
                    hora_inicio.strftime(
                        "%H:%M"
                    ),

                "fecha_fin":
                    fecha_fin.strftime(
                        "%Y-%m-%d"
                    ),

                "hora_fin":
                    hora_fin.strftime(
                        "%H:%M"
                    ),

                "estado":
                    ESTADO_PROGRAMADA,

                "pendiente":
                    ESTADO_PENDIENTE,

                "id":
                    int(cap_id),
            }
        )

        # ----------------------------------------------------
        # SEGURIDAD:
        # SI NO ERA PENDIENTE, NO HACER NADA
        # ----------------------------------------------------

        if resultado.rowcount != 1:

            raise ValueError(
                "No se encontró una capacitación pendiente "
                f"con el identificador #{cap_id}. "
                "Es posible que ya haya sido programada "
                "o descartada."
            )

        # ----------------------------------------------------
        # 2. RECUPERAR CAPACITACIÓN
        # ----------------------------------------------------

        fila = conn.execute(

            text(
                f"""
                SELECT *
                FROM {TABLA_CAPACITACIONES}

                WHERE id = :id
                """
            ),

            {
                "id":
                    int(cap_id)
            }

        ).mappings().first()

        if not fila:

            raise ValueError(
                "No se pudo recuperar "
                "la capacitación programada."
            )

        capacitacion = dict(
            fila
        )

        # ----------------------------------------------------
        # 3. REGISTRAR EN PLAN ANUAL
        # ----------------------------------------------------

        
        fila_plan = (
            registrar_capacitacion_en_plan(
            capacitacion,
            conn=conn,
            anio=fecha_inicio.year
            )
        )


    # ========================================================
    # ACTUALIZAR ESTADO DEL AGENTE
    # ========================================================

    try:

        cambiar_estado_por_capacitacion(
            cap_id,
            ACCION_PROGRAMADA
        )

    except Exception as error:

        print(
            "Advertencia actualizando "
            f"estado del agente: {error}"
        )

    # ========================================================
    # DEVOLVER INFORMACIÓN
    # ========================================================

    capacitacion[
        "fila_plan_anual"
    ] = fila_plan

    return capacitacion


# ============================================================
# DESCARTAR CAPACITACIÓN PENDIENTE
# ============================================================

def descartar_pendiente(
    cap_id
):
    """
    Elimina una capacitación pendiente
    que todavía no ha sido programada.
    """

    asegurar_columnas()

    df = cargar_capacitaciones()

    fila = df[
        df["id"]
        ==
        int(cap_id)
    ]

    with engine.begin() as conn:

        conn.execute(

            text(
                f"""
                DELETE FROM {TABLA_CAPACITACIONES}

                WHERE id = :id

                AND estado = :estado
                """
            ),

            {
                "id":
                    int(cap_id),

                "estado":
                    ESTADO_PENDIENTE,
            }
        )

    # --------------------------------------------------------
    # ELIMINAR MATERIAL FÍSICO
    # --------------------------------------------------------

    if not fila.empty:

        ruta = ruta_material(
            fila.iloc[0].get(
                "material_ruta"
            )
        )

        if ruta:

            try:

                os.remove(
                    ruta
                )

            except OSError:

                pass

    # --------------------------------------------------------
    # ACTUALIZAR AGENTE
    # --------------------------------------------------------

    try:

        cambiar_estado_por_capacitacion(
            cap_id,
            ACCION_DESCARTADA
        )

    except Exception:

        pass
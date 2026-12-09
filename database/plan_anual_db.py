
import json
import math
import os
from datetime import date, datetime
from io import BytesIO

import pandas as pd
from openpyxl import load_workbook
from sqlalchemy import text

from database.conexion import obtener_motor

engine = obtener_motor()


# ============================================================
# TABLAS INDEPENDIENTES POR AÑO
# ============================================================

def _tablas_plan(anio=2026):

    anio = int(anio)

    # Mantener intactas las tablas actuales de 2026.
    if anio == 2026:
        return "plan_anual_hojas", "plan_anual_registros"

    if anio < 2000 or anio > 2100:
        raise ValueError("Año de plan no válido.")

    return (
        f"plan_anual_hojas_{anio}",
        f"plan_anual_registros_{anio}"
    )


# ============================================================
# INICIALIZAR TABLAS
# ============================================================

def inicializar_tablas_plan(anio=2026):

    tabla_hojas, tabla_registros = _tablas_plan(anio)

    with engine.begin() as conn:

        conn.execute(text(f"""
            CREATE TABLE IF NOT EXISTS {tabla_hojas} (

                id SERIAL PRIMARY KEY,

                nombre VARCHAR(255) UNIQUE NOT NULL,

                orden INTEGER NOT NULL,

                total_columnas INTEGER DEFAULT 1,

                total_filas INTEGER DEFAULT 0,

                fecha_importacion TIMESTAMP DEFAULT NOW()
            )
        """))

        conn.execute(text(f"""
            CREATE TABLE IF NOT EXISTS {tabla_registros} (

                id SERIAL PRIMARY KEY,

                hoja VARCHAR(255) NOT NULL,

                fila_excel INTEGER NOT NULL,

                datos JSONB NOT NULL DEFAULT '{{}}'::jsonb,

                fecha_creacion TIMESTAMP DEFAULT NOW(),

                fecha_actualizacion TIMESTAMP DEFAULT NOW(),

                UNIQUE (hoja, fila_excel)
            )
        """))

        conn.execute(text(f"""
            CREATE INDEX IF NOT EXISTS idx_{tabla_registros}_hoja

            ON {tabla_registros} (hoja)
        """))


# ============================================================
# LIMPIAR VALORES
# ============================================================

def _limpiar_valor(valor):

    if valor is None:
        return None

    if isinstance(valor, (datetime, date)):
        return valor.isoformat()

    if isinstance(valor, float):

        if math.isnan(valor) or math.isinf(valor):
            return None

    try:

        if pd.isna(valor):
            return None

    except (TypeError, ValueError):
        pass

    if isinstance(valor, (int, float, bool)):
        return valor

    return str(valor)


# ============================================================
# CONVERTIR NÚMERO DE COLUMNA A LETRA
# ============================================================

def _letra_columna(numero):

    resultado = ""

    while numero:

        numero, resto = divmod(numero - 1, 26)

        resultado = chr(65 + resto) + resultado

    return resultado


# ============================================================
# IMPORTAR LIBRO EXCEL
# ============================================================

def importar_libro_excel(archivo, anio=2026):

    anio = int(anio)

    inicializar_tablas_plan(anio)

    tabla_hojas, tabla_registros = _tablas_plan(anio)

    if hasattr(archivo, "getvalue"):

        contenido = archivo.getvalue()

    elif isinstance(archivo, (str, os.PathLike)):

        with open(archivo, "rb") as f:
            contenido = f.read()

    else:

        contenido = archivo

    libro = load_workbook(
        BytesIO(contenido),
        data_only=False
    )

    hojas_importadas = 0
    registros_importados = 0

    with engine.begin() as conn:

        # Solo elimina información del año seleccionado.
        conn.execute(
            text(f"DELETE FROM {tabla_registros}")
        )

        conn.execute(
            text(f"DELETE FROM {tabla_hojas}")
        )

        for orden, ws in enumerate(
            libro.worksheets,
            start=1
        ):

            # ------------------------------------------------
            # ACTUALIZAR REFERENCIAS DEL AÑO
            # ------------------------------------------------

            for fila in ws.iter_rows():

                for celda in fila:

                    if (
                        isinstance(celda.value, str)
                        and "2026" in celda.value
                    ):

                        celda.value = celda.value.replace(
                            "2026",
                            str(anio)
                        )

            # ------------------------------------------------
            # NOMBRE DE LA HOJA
            # ------------------------------------------------

            nombre_hoja = ws.title

            if nombre_hoja == "Plan Anual de Trabajo 2026":

                nombre_hoja = (
                    f"Plan Anual de Trabajo {anio}"
                )

            elif "2026" in nombre_hoja:

                nombre_hoja = nombre_hoja.replace(
                    "2026",
                    str(anio)
                )

            total_columnas = max(
                ws.max_column,
                1
            )

            registros = []

            # ------------------------------------------------
            # LEER TODAS LAS FILAS Y COLUMNAS
            # ------------------------------------------------

            for numero_fila in range(
                1,
                ws.max_row + 1
            ):

                datos = {

                    _letra_columna(numero_columna):
                    _limpiar_valor(
                        ws.cell(
                            row=numero_fila,
                            column=numero_columna
                        ).value
                    )

                    for numero_columna in range(
                        1,
                        total_columnas + 1
                    )
                }

                if any(
                    v is not None and v != ""
                    for v in datos.values()
                ):

                    registros.append({

                        "hoja": nombre_hoja,

                        "fila_excel": numero_fila,

                        "datos": json.dumps(
                            datos,
                            ensure_ascii=False,
                            allow_nan=False
                        )
                    })

            # ------------------------------------------------
            # REGISTRAR HOJA
            # ------------------------------------------------

            conn.execute(
                text(f"""
                    INSERT INTO {tabla_hojas}

                    (
                        nombre,
                        orden,
                        total_columnas,
                        total_filas
                    )

                    VALUES

                    (
                        :nombre,
                        :orden,
                        :total_columnas,
                        :total_filas
                    )
                """),

                {
                    "nombre": nombre_hoja,
                    "orden": orden,
                    "total_columnas": total_columnas,
                    "total_filas": len(registros)
                }
            )

            # ------------------------------------------------
            # REGISTRAR INFORMACIÓN
            # ------------------------------------------------

            if registros:

                conn.execute(
                    text(f"""
                        INSERT INTO {tabla_registros}

                        (
                            hoja,
                            fila_excel,
                            datos
                        )

                        VALUES

                        (
                            :hoja,
                            :fila_excel,
                            CAST(:datos AS JSONB)
                        )
                    """),

                    registros
                )

            hojas_importadas += 1

            registros_importados += len(registros)

    return (
        hojas_importadas,
        registros_importados
    )


# ============================================================
# OBTENER HOJAS
# ============================================================

def obtener_hojas_plan(anio=2026):

    inicializar_tablas_plan(anio)

    tabla_hojas, _ = _tablas_plan(anio)

    with engine.connect() as conn:

        filas = conn.execute(
            text(f"""
                SELECT nombre

                FROM {tabla_hojas}

                ORDER BY orden ASC
            """)
        ).fetchall()

    return [
        fila[0]
        for fila in filas
    ]


# ============================================================
# INFORMACIÓN DE UNA HOJA
# ============================================================

def obtener_informacion_hoja(
    nombre_hoja,
    anio=2026
):

    inicializar_tablas_plan(anio)

    tabla_hojas, _ = _tablas_plan(anio)

    with engine.connect() as conn:

        fila = conn.execute(
            text(f"""
                SELECT
                    total_columnas,
                    total_filas

                FROM {tabla_hojas}

                WHERE nombre = :nombre
            """),

            {
                "nombre": nombre_hoja
            }
        ).fetchone()

    if not fila:
        return 1, 0

    return (
        int(fila[0]),
        int(fila[1])
    )


# ============================================================
# CARGAR HOJA
# ============================================================

def cargar_hoja_plan(
    nombre_hoja,
    anio=2026
):

    inicializar_tablas_plan(anio)

    _, tabla_registros = _tablas_plan(anio)

    with engine.connect() as conn:

        filas = conn.execute(
            text(f"""
                SELECT
                    fila_excel,
                    datos

                FROM {tabla_registros}

                WHERE hoja = :hoja

                ORDER BY fila_excel ASC
            """),

            {
                "hoja": nombre_hoja
            }
        ).fetchall()

    total_columnas, _ = obtener_informacion_hoja(
        nombre_hoja,
        anio
    )

    columnas = [
        _letra_columna(i)
        for i in range(1, total_columnas + 1)
    ]

    registros = []

    for fila_excel, datos in filas:

        if isinstance(datos, str):
            datos = json.loads(datos)

        registro = {
            "Fila Excel": fila_excel
        }

        registro.update({

            col: (datos or {}).get(col)

            for col in columnas
        })

        registros.append(registro)

    return pd.DataFrame(
        registros,
        columns=["Fila Excel"] + columnas
    )


# ============================================================
# GUARDAR HOJA
# ============================================================

def guardar_hoja_plan(
    nombre_hoja,
    dataframe,
    anio=2026
):

    inicializar_tablas_plan(anio)

    _, tabla_registros = _tablas_plan(anio)

    df = dataframe.copy()

    with engine.begin() as conn:

        max_fila = conn.execute(
            text(f"""
                SELECT COALESCE(MAX(fila_excel), 0)

                FROM {tabla_registros}

                WHERE hoja = :hoja
            """),

            {
                "hoja": nombre_hoja
            }
        ).scalar()

        siguiente_fila = int(max_fila or 0) + 1

        nuevos = []

        for _, fila in df.iterrows():

            datos = {

                col: _limpiar_valor(fila[col])

                for col in df.columns

                if col != "Fila Excel"
            }

            if not any(
                v is not None and v != ""
                for v in datos.values()
            ):
                continue

            numero = fila.get("Fila Excel")

            try:

                if pd.isna(numero):
                    numero = None

            except (TypeError, ValueError):
                pass

            if numero is None:

                numero = siguiente_fila

                siguiente_fila += 1

            nuevos.append({

                "hoja": nombre_hoja,

                "fila_excel": int(numero),

                "datos": json.dumps(
                    datos,
                    ensure_ascii=False,
                    allow_nan=False
                )
            })

        conn.execute(
            text(f"""
                DELETE FROM {tabla_registros}

                WHERE hoja = :hoja
            """),

            {
                "hoja": nombre_hoja
            }
        )

        if nuevos:

            conn.execute(
                text(f"""
                    INSERT INTO {tabla_registros}

                    (
                        hoja,
                        fila_excel,
                        datos
                    )

                    VALUES

                    (
                        :hoja,
                        :fila_excel,
                        CAST(:datos AS JSONB)
                    )
                """),

                nuevos
            )

        conn.execute(
            text(f"""
                UPDATE {_tablas_plan(anio)[0]}

                SET total_filas = :total

                WHERE nombre = :nombre
            """),

            {
                "total": len(nuevos),
                "nombre": nombre_hoja
            }
        )

    return len(nuevos)


# ============================================================
# ELIMINAR HOJA
# ============================================================

def eliminar_hoja_plan(
    nombre_hoja,
    anio=2026
):

    inicializar_tablas_plan(anio)

    tabla_hojas, tabla_registros = _tablas_plan(anio)

    with engine.begin() as conn:

        conn.execute(
            text(f"""
                DELETE FROM {tabla_registros}

                WHERE hoja = :hoja
            """),

            {
                "hoja": nombre_hoja
            }
        )

        conn.execute(
            text(f"""
                UPDATE {tabla_hojas}

                SET total_filas = 0

                WHERE nombre = :nombre
            """),

            {
                "nombre": nombre_hoja
            }
        )


# ============================================================
# RESUMEN GENERAL
# ============================================================

def obtener_resumen_plan(anio=2026):

    inicializar_tablas_plan(anio)

    tabla_hojas, _ = _tablas_plan(anio)

    with engine.connect() as conn:

        fila = conn.execute(
            text(f"""
                SELECT
                    COUNT(DISTINCT nombre),
                    COALESCE(SUM(total_filas), 0)

                FROM {tabla_hojas}
            """)
        ).fetchone()

    return (
        int(fila[0]),
        int(fila[1])
    )


# ============================================================
# REGISTRAR CAPACITACIÓN AUTOMÁTICAMENTE
# ============================================================

def registrar_capacitacion_en_plan(
    capacitacion,
    conn=None,
    anio=None
):

    import re

    if anio is None:

        anio = int(
            str(
                capacitacion.get("fecha_inicio", "")
            )[:4]
        )

    anio = int(anio)

    tabla_hojas, tabla_registros = _tablas_plan(anio)

    if conn is None:

        inicializar_tablas_plan(anio)

        with engine.begin() as nueva_conexion:

            return registrar_capacitacion_en_plan(
                capacitacion,
                conn=nueva_conexion,
                anio=anio
            )

    cap_id = int(capacitacion["id"])

    nombre = str(
        capacitacion.get("nombre", "")
    ).strip()

    if not nombre:

        raise ValueError(
            "La capacitación no tiene nombre."
        )

    fecha_inicio = datetime.strptime(
        str(capacitacion["fecha_inicio"])[:10],
        "%Y-%m-%d"
    ).date()

    fecha_fin = datetime.strptime(
        str(capacitacion["fecha_fin"])[:10],
        "%Y-%m-%d"
    ).date()

    hora_inicio = str(
        capacitacion["hora_inicio"]
    )[:5]

    hora_fin = str(
        capacitacion["hora_fin"]
    )[:5]

    if (
        fecha_inicio.year != anio
        or fecha_fin.year != anio
    ):

        raise ValueError(
            f"La capacitación debe estar programada dentro del año {anio}."
        )

    if fecha_fin < fecha_inicio:

        raise ValueError(
            "La fecha final no puede ser anterior a la inicial."
        )

    # --------------------------------------------------------
    # IDENTIFICAR LA HOJA DEL AÑO
    # --------------------------------------------------------

    hoja = f"Plan Anual de Trabajo {anio}"

    existe = conn.execute(
        text(f"""
            SELECT COUNT(*)

            FROM {tabla_hojas}

            WHERE nombre = :hoja
        """),

        {
            "hoja": hoja
        }
    ).scalar()

    if not existe:

        raise ValueError(
            f"No se encontró la hoja principal del Plan Anual {anio}. "
            "Primero debes importar el Excel."
        )

    # --------------------------------------------------------
    # CARGAR REGISTROS
    # --------------------------------------------------------

    resultado = conn.execute(
        text(f"""
            SELECT
                fila_excel,
                datos

            FROM {tabla_registros}

            WHERE hoja = :hoja

            ORDER BY fila_excel
        """),

        {
            "hoja": hoja
        }
    ).fetchall()

    registros = {}

    for numero, datos in resultado:

        if isinstance(datos, str):
            datos = json.loads(datos)

        registros[int(numero)] = dict(datos or {})

    # --------------------------------------------------------
    # LOCALIZAR TOTALES
    # --------------------------------------------------------

    fila_totales = None

    for numero, datos in registros.items():

        texto = str(
            datos.get("A") or ""
        ).upper()

        if "TOTAL ACTIVIDADES PLANIFICADAS" in texto:

            fila_totales = numero

            break

    if fila_totales is None:

        raise ValueError(
            "No se encontró la fila de totales del cronograma."
        )

    # --------------------------------------------------------
    # EVITAR DUPLICADOS
    # --------------------------------------------------------

    marcador = f"[CAPACITACION_ID:{cap_id}]"

    fila_destino = None

    for numero, datos in registros.items():

        observaciones = str(
            datos.get("AE") or ""
        )

        if marcador in observaciones:

            fila_destino = numero

            break

    # --------------------------------------------------------
    # BUSCAR FILA VACÍA
    # --------------------------------------------------------

    if fila_destino is None:

        for numero in range(17, fila_totales):

            datos = registros.get(numero, {})

            tiene_contenido = any(
                valor not in (None, "")
                for valor in datos.values()
            )

            if not tiene_contenido:

                fila_destino = numero

                break

    # --------------------------------------------------------
    # INSERTAR FILA SI NO EXISTE ESPACIO
    # --------------------------------------------------------

    if fila_destino is None:

        fila_destino = fila_totales

        filas_mover = sorted(
            [
                numero
                for numero in registros
                if numero >= fila_destino
            ],
            reverse=True
        )

        for anterior in filas_mover:

            datos = dict(
                registros[anterior]
            )

            nueva = anterior + 1

            for columna, valor in list(datos.items()):

                if (
                    isinstance(valor, str)
                    and valor.startswith("=")
                ):

                    def desplazar(match):

                        referencia = match.group(1)

                        numero_ref = int(match.group(2))

                        if numero_ref >= fila_destino:
                            numero_ref += 1

                        return referencia + str(numero_ref)

                    datos[columna] = re.sub(
                        r"(\$?[A-Z]{1,3}\$?)(\d+)",
                        desplazar,
                        valor
                    )

            conn.execute(
                text(f"""
                    UPDATE {tabla_registros}

                    SET
                        fila_excel = :nueva,
                        datos = CAST(:datos AS JSONB),
                        fecha_actualizacion = NOW()

                    WHERE hoja = :hoja

                    AND fila_excel = :anterior
                """),

                {
                    "nueva": nueva,
                    "anterior": anterior,
                    "hoja": hoja,
                    "datos": json.dumps(
                        datos,
                        ensure_ascii=False,
                        allow_nan=False
                    )
                }
            )

            registros[nueva] = datos

            del registros[anterior]

        fila_totales += 1

    # --------------------------------------------------------
    # PREPARAR ACTIVIDAD
    # --------------------------------------------------------

    datos = dict(
        registros.get(fila_destino, {})
    )

    origen = str(
        capacitacion.get("origen_riesgo") or ""
    ).strip()

    if not origen:
        origen = "Cultura de Seguridad"

    if nombre.lower().startswith("capacitación:"):

        actividad = nombre

    else:

        actividad = f"Capacitación: {nombre}"

    datos["A"] = "HACER"
    datos["B"] = origen
    datos["C"] = actividad
    datos["D"] = "1 capacitación; ≥90% de cobertura"
    datos["E"] = "Profesional SST"

    # --------------------------------------------------------
    # MESES DEL CRONOGRAMA
    # --------------------------------------------------------

    columnas_planificadas = [
        "F", "H", "J", "L", "N", "P",
        "R", "T", "V", "X", "Z", "AB"
    ]

    for columna in columnas_planificadas:

        datos[columna] = None

    for mes in range(
        fecha_inicio.month,
        fecha_fin.month + 1
    ):

        columna = columnas_planificadas[mes - 1]

        datos[columna] = 1

    # --------------------------------------------------------
    # EVIDENCIAS Y OBSERVACIONES
    # --------------------------------------------------------

    asistentes = capacitacion.get(
        "empleados",
        ""
    )

    if isinstance(asistentes, (list, tuple)):

        asistentes = ", ".join(
            map(str, asistentes)
        )

    observaciones = (
        f"{marcador} | "
        f"Fecha: {fecha_inicio.strftime('%d/%m/%Y')} | "
        f"Hora: {hora_inicio} - {hora_fin} | "
        f"Fecha final: {fecha_fin.strftime('%d/%m/%Y')} | "
        f"Asistentes: {asistentes}."
    )

    datos["AD"] = "Registro de asistencia y evaluación"

    datos["AE"] = observaciones

    datos["AF"] = "PROPIOS"

    # --------------------------------------------------------
    # GUARDAR CAPACITACIÓN
    # --------------------------------------------------------

    conn.execute(
        text(f"""
            INSERT INTO {tabla_registros}

            (
                hoja,
                fila_excel,
                datos
            )

            VALUES

            (
                :hoja,
                :fila,
                CAST(:datos AS JSONB)
            )

            ON CONFLICT (hoja, fila_excel)

            DO UPDATE SET

                datos = EXCLUDED.datos,

                fecha_actualizacion = NOW()
        """),

        {
            "hoja": hoja,
            "fila": fila_destino,
            "datos": json.dumps(
                datos,
                ensure_ascii=False,
                allow_nan=False
            )
        }
    )

    registros[fila_destino] = datos

    # --------------------------------------------------------
    # ACTUALIZAR TOTALES
    # --------------------------------------------------------

    filas_actividad = [

        numero

        for numero, fila in registros.items()

        if (
            17 <= numero < fila_totales

            and str(fila.get("A") or "").upper()

            in (
                "PLANEAR",
                "HACER",
                "VERIFICAR",
                "ACTUAR"
            )
        )
    ]

    ultima_fila = max(
        filas_actividad,
        default=17
    )

    datos_totales = dict(
        registros.get(fila_totales, {})
    )

    for numero_columna in range(6, 30):

        letra = _letra_columna(numero_columna)

        datos_totales[letra] = (
            f"=SUM({letra}17:{letra}{ultima_fila})"
        )

    conn.execute(
        text(f"""
            INSERT INTO {tabla_registros}

            (
                hoja,
                fila_excel,
                datos
            )

            VALUES

            (
                :hoja,
                :fila,
                CAST(:datos AS JSONB)
            )

            ON CONFLICT (hoja, fila_excel)

            DO UPDATE SET

                datos = EXCLUDED.datos,

                fecha_actualizacion = NOW()
        """),

        {
            "hoja": hoja,
            "fila": fila_totales,
            "datos": json.dumps(
                datos_totales,
                ensure_ascii=False,
                allow_nan=False
            )
        }
    )

    # --------------------------------------------------------
    # ACTUALIZAR CONTADOR
    # --------------------------------------------------------

    total = conn.execute(
        text(f"""
            SELECT COUNT(*)

            FROM {tabla_registros}

            WHERE hoja = :hoja
        """),

        {
            "hoja": hoja
        }
    ).scalar()

    conn.execute(
        text(f"""
            UPDATE {tabla_hojas}

            SET total_filas = :total

            WHERE nombre = :hoja
        """),

        {
            "total": int(total or 0),
            "hoja": hoja
        }
    )

    return fila_destino

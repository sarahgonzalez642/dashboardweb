import hashlib
import json
from datetime import datetime

import pandas as pd
from sqlalchemy import text

from database.conexion import obtener_motor


engine = obtener_motor()

TABLA_MATRIZ = "matriz_legal"
TABLA_HALLAZGOS = "hallazgos_normativos"
TABLA_EJECUCIONES = "ejecuciones_agente_legal"

HOJA_NORMOGRAMA = "Normograma y Seguimiento 2026"


COLUMNAS_MATRIZ = [
    "numero",
    "norma",
    "fecha_expedicion",
    "estado_juridico",
    "autoridad_reguladora",
    "a_quienes_aplica",
    "descripcion",
    "descripcion_complementaria",
    "articulos_que_aplica",
    "plan_de_accion",
    "responsable",
    "cumple",
    "tipo_requisito",
    "justificacion",
    "fuente_primaria",
    "obligacion_verificable",
    "evidencia_objetiva",
    "estado_implementacion",
    "nivel",
    "riesgo",
    "id_requisito",
    "estado_juridico_detalle",
    "fuente_primaria_detalle",
    "obligacion_verificable_detalle",
    "evidencia_objetiva_detalle",
    "estado_implementacion_detalle",
    "criticidad",
    "plan_de_accion_detallado",
]


MAPA_EXCEL = {
    "NÚMERO": "numero",
    "NORMA": "norma",
    "FECHA EXPEDICIÓN": "fecha_expedicion",
    "ESTADO JURÍDICO": "estado_juridico",
    "AUTORIDAD REGULADORA": "autoridad_reguladora",
    "¿A QUIÉNES APLICA?": "a_quienes_aplica",
    "DESCRIPCIÓN": "descripcion",
    "DESCRIPCIÓN COMPLEMENTARIA": "descripcion_complementaria",
    "ARTÍCULOS QUE APLICA": "articulos_que_aplica",
    "PLAN DE ACCIÓN": "plan_de_accion",
    "RESPONSABLE": "responsable",
    "CUMPLE": "cumple",
    "TIPO REQUISITO": "tipo_requisito",
    "JUSTIFICACIÓN": "justificacion",
    "FUENTE PRIMARIA": "fuente_primaria",
    "OBLIGACIÓN VERIFICABLE": "obligacion_verificable",
    "EVIDENCIA OBJETIVA": "evidencia_objetiva",
    "ESTADO IMPLEMENTACIÓN": "estado_implementacion",
    "NIVEL (%)": "nivel",
    "RIESGO": "riesgo",
    "ID REQUISITO": "id_requisito",
    "ESTADO JURÍDICO (DETALLE)": "estado_juridico_detalle",
    "FUENTE PRIMARIA (DETALLE)": "fuente_primaria_detalle",
    "OBLIGACIÓN VERIFICABLE (DETALLE)": "obligacion_verificable_detalle",
    "EVIDENCIA OBJETIVA (DETALLE)": "evidencia_objetiva_detalle",
    "ESTADO IMPLEMENTACIÓN (DETALLE)": "estado_implementacion_detalle",
    "CRITICIDAD": "criticidad",
    "PLAN DE ACCIÓN DETALLADO": "plan_de_accion_detallado",
}


def inicializar_tablas_normograma():
    with engine.begin() as conn:

        conn.execute(text(f"""
            CREATE TABLE IF NOT EXISTS {TABLA_MATRIZ} (
                id SERIAL PRIMARY KEY,

                numero TEXT,
                norma TEXT,
                fecha_expedicion TEXT,
                estado_juridico TEXT,
                autoridad_reguladora TEXT,
                a_quienes_aplica TEXT,
                descripcion TEXT,
                descripcion_complementaria TEXT,
                articulos_que_aplica TEXT,
                plan_de_accion TEXT,
                responsable TEXT,
                cumple TEXT,
                tipo_requisito TEXT,
                justificacion TEXT,
                fuente_primaria TEXT,
                obligacion_verificable TEXT,
                evidencia_objetiva TEXT,
                estado_implementacion TEXT,
                nivel TEXT,
                riesgo TEXT,
                id_requisito TEXT,
                estado_juridico_detalle TEXT,
                fuente_primaria_detalle TEXT,
                obligacion_verificable_detalle TEXT,
                evidencia_objetiva_detalle TEXT,
                estado_implementacion_detalle TEXT,
                criticidad TEXT,
                plan_de_accion_detallado TEXT,

                fecha_creacion TIMESTAMP DEFAULT NOW(),
                fecha_actualizacion TIMESTAMP DEFAULT NOW()
            )
        """))

        conn.execute(text(f"""
            CREATE TABLE IF NOT EXISTS {TABLA_HALLAZGOS} (
                id SERIAL PRIMARY KEY,

                titulo TEXT NOT NULL,
                tipo_norma TEXT,
                numero_norma TEXT,
                fecha_norma TEXT,
                entidad TEXT,
                descripcion TEXT,
                aplicabilidad TEXT,
                nivel_aplicabilidad TEXT,
                obligaciones TEXT,
                acciones_sugeridas TEXT,
                fuente_url TEXT NOT NULL,
                fuente_nombre TEXT,
                fecha_detectado TIMESTAMP DEFAULT NOW(),
                estado TEXT DEFAULT 'PENDIENTE_REVISION',
                revisado_por TEXT,
                fecha_revision TIMESTAMP,
                observaciones TEXT,
                huella TEXT UNIQUE
            )
        """))

        conn.execute(text(f"""
            CREATE TABLE IF NOT EXISTS {TABLA_EJECUCIONES} (
                id SERIAL PRIMARY KEY,
                fecha_inicio TIMESTAMP DEFAULT NOW(),
                fecha_fin TIMESTAMP,
                fuentes_consultadas INTEGER DEFAULT 0,
                documentos_encontrados INTEGER DEFAULT 0,
                hallazgos_nuevos INTEGER DEFAULT 0,
                estado TEXT,
                detalle TEXT
            )
        """))


def contar_matriz():
    inicializar_tablas_normograma()

    with engine.connect() as conn:
        return conn.execute(
            text(f"SELECT COUNT(*) FROM {TABLA_MATRIZ}")
        ).scalar()


def cargar_matriz_legal(busqueda=""):
    inicializar_tablas_normograma()

    consulta = f"""
        SELECT *
        FROM {TABLA_MATRIZ}
    """

    parametros = {}

    if busqueda:
        consulta += """
            WHERE
                LOWER(COALESCE(norma, '')) LIKE LOWER(:q)
                OR LOWER(COALESCE(descripcion, '')) LIKE LOWER(:q)
                OR LOWER(COALESCE(autoridad_reguladora, '')) LIKE LOWER(:q)
                OR LOWER(COALESCE(tipo_requisito, '')) LIKE LOWER(:q)
                OR LOWER(COALESCE(responsable, '')) LIKE LOWER(:q)
        """
        parametros["q"] = f"%{busqueda}%"

    consulta += " ORDER BY id ASC"

    with engine.connect() as conn:
        return pd.read_sql(
            text(consulta),
            conn,
            params=parametros
        )


def insertar_norma(datos):
    inicializar_tablas_normograma()

    datos_limpios = {
        columna: datos.get(columna)
        for columna in COLUMNAS_MATRIZ
    }

    columnas = list(datos_limpios.keys())

    nombres = ", ".join(columnas)
    parametros = ", ".join(f":{c}" for c in columnas)

    with engine.begin() as conn:
        result = conn.execute(
            text(f"""
                INSERT INTO {TABLA_MATRIZ}
                ({nombres})
                VALUES ({parametros})
                RETURNING id
            """),
            datos_limpios
        )

        return result.scalar()


def actualizar_norma(id_norma, datos):
    inicializar_tablas_normograma()

    datos_limpios = {
        columna: datos.get(columna)
        for columna in COLUMNAS_MATRIZ
    }

    datos_limpios["id"] = int(id_norma)

    asignaciones = ", ".join(
        f"{columna} = :{columna}"
        for columna in COLUMNAS_MATRIZ
    )

    with engine.begin() as conn:
        conn.execute(
            text(f"""
                UPDATE {TABLA_MATRIZ}
                SET
                    {asignaciones},
                    fecha_actualizacion = NOW()
                WHERE id = :id
            """),
            datos_limpios
        )


def eliminar_norma(id_norma):
    inicializar_tablas_normograma()

    with engine.begin() as conn:
        conn.execute(
            text(f"""
                DELETE FROM {TABLA_MATRIZ}
                WHERE id = :id
            """),
            {"id": int(id_norma)}
        )


def _a_texto(valor):
    """Convierte cualquier celda a texto limpio; vacíos y NaN pasan a None."""
    if valor is None:
        return None

    try:
        if pd.isna(valor):
            return None
    except (TypeError, ValueError):
        pass

    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))

    if isinstance(valor, pd.Timestamp):
        return valor.strftime("%Y-%m-%d")

    texto = str(valor).strip()

    if texto == "" or texto.lower() in ("nan", "nat", "none"):
        return None

    return texto


def guardar_dataframe_normograma(df):
    """
    Sincroniza las filas editadas desde st.data_editor.
    Solo guarda las filas que cambiaron (rápido incluso con 452+ filas).
    """
    inicializar_tablas_normograma()

    if df is None or df.empty:
        return 0

    df = df.copy()

    for columna in COLUMNAS_MATRIZ:
        if columna not in df.columns:
            df[columna] = None

    nombres = ", ".join(COLUMNAS_MATRIZ)

    with engine.connect() as conn:
        actual = pd.read_sql(
            text(f"SELECT id, {nombres} FROM {TABLA_MATRIZ}"),
            conn
        )

    actual_map = {
        int(r["id"]): {c: _a_texto(r[c]) for c in COLUMNAS_MATRIZ}
        for _, r in actual.iterrows()
    }

    nuevos = []
    cambios = []

    for _, fila in df.iterrows():

        datos = {
            c: _a_texto(fila.get(c))
            for c in COLUMNAS_MATRIZ
        }

        id_valor = fila.get("id")

        if pd.isna(id_valor) or str(id_valor).strip() == "":
            nuevos.append(datos)
            continue

        id_int = int(float(id_valor))

        if actual_map.get(id_int) != datos:
            datos["id"] = id_int
            cambios.append(datos)

    asignaciones = ", ".join(
        f"{c} = :{c}" for c in COLUMNAS_MATRIZ
    )
    parametros = ", ".join(
        f":{c}" for c in COLUMNAS_MATRIZ
    )

    with engine.begin() as conn:

        if cambios:
            conn.execute(
                text(f"""
                    UPDATE {TABLA_MATRIZ}
                    SET {asignaciones}, fecha_actualizacion = NOW()
                    WHERE id = :id
                """),
                cambios
            )

        if nuevos:
            conn.execute(
                text(f"""
                    INSERT INTO {TABLA_MATRIZ} ({nombres})
                    VALUES ({parametros})
                """),
                nuevos
            )

    return len(cambios) + len(nuevos)


def leer_registros_excel_normograma(ruta_excel):
    """Lee la hoja del normograma y devuelve una lista de dicts listos para insertar."""
    df = pd.read_excel(
        ruta_excel,
        sheet_name=HOJA_NORMOGRAMA,
        header=3,
        dtype=object
    )

    df.columns = [str(c).strip() for c in df.columns]
    df = df.rename(columns=MAPA_EXCEL)

    for columna in COLUMNAS_MATRIZ:
        if columna not in df.columns:
            df[columna] = None

    df = df[COLUMNAS_MATRIZ]

    registros = []

    for _, fila in df.iterrows():

        datos = {c: _a_texto(fila[c]) for c in COLUMNAS_MATRIZ}

        if not (datos["numero"] or datos["norma"] or datos["descripcion"]):
            continue

        registros.append(datos)

    return registros


def importar_excel_normograma(ruta_excel, reemplazar=False):
    """Importa todo en UNA sola transacción: o entran todos o ninguno."""
    inicializar_tablas_normograma()

    registros = leer_registros_excel_normograma(ruta_excel)

    if not registros:
        return 0

    nombres = ", ".join(COLUMNAS_MATRIZ)
    parametros = ", ".join(f":{c}" for c in COLUMNAS_MATRIZ)

    with engine.begin() as conn:

        if reemplazar:
            conn.execute(
                text(f"TRUNCATE TABLE {TABLA_MATRIZ} RESTART IDENTITY")
            )

        conn.execute(
            text(f"""
                INSERT INTO {TABLA_MATRIZ} ({nombres})
                VALUES ({parametros})
            """),
            registros
        )

    return len(registros)


def cargar_hallazgos_normativos():
    inicializar_tablas_normograma()

    with engine.connect() as conn:
        return pd.read_sql(
            text(f"""
                SELECT *
                FROM {TABLA_HALLAZGOS}
                ORDER BY fecha_detectado DESC
            """),
            conn
        )


def guardar_hallazgo(hallazgo):
    inicializar_tablas_normograma()

    # La huella depende solo del enlace real (título + URL), no de lo que
    # el modelo "interprete", para que el mismo documento no se duplique
    # entre corridas.
    texto_huella = "|".join([
        str(hallazgo.get("titulo", "")),
        str(hallazgo.get("fuente_url", ""))
    ])

    huella = hashlib.sha256(
        texto_huella.encode("utf-8")
    ).hexdigest()

    with engine.begin() as conn:

        resultado = conn.execute(
            text(f"""
                INSERT INTO {TABLA_HALLAZGOS}
                (
                    titulo,
                    tipo_norma,
                    numero_norma,
                    fecha_norma,
                    entidad,
                    descripcion,
                    aplicabilidad,
                    nivel_aplicabilidad,
                    obligaciones,
                    acciones_sugeridas,
                    fuente_url,
                    fuente_nombre,
                    estado,
                    huella
                )
                VALUES
                (
                    :titulo,
                    :tipo_norma,
                    :numero_norma,
                    :fecha_norma,
                    :entidad,
                    :descripcion,
                    :aplicabilidad,
                    :nivel_aplicabilidad,
                    :obligaciones,
                    :acciones_sugeridas,
                    :fuente_url,
                    :fuente_nombre,
                    'PENDIENTE_REVISION',
                    :huella
                )
                ON CONFLICT (huella) DO NOTHING
            """),
            {
                **hallazgo,
                "huella": huella
            }
        )

        # True solo si el hallazgo era nuevo (no estaba ya en la tabla).
        return resultado.rowcount > 0

def actualizar_estado_hallazgo(
    id_hallazgo,
    estado,
    revisado_por=None,
    observaciones=None
):
    with engine.begin() as conn:
        conn.execute(
            text(f"""
                UPDATE {TABLA_HALLAZGOS}
                SET
                    estado = :estado,
                    revisado_por = :revisado_por,
                    fecha_revision = NOW(),
                    observaciones = :observaciones
                WHERE id = :id
            """),
            {
                "id": int(id_hallazgo),
                "estado": estado,
                "revisado_por": revisado_por,
                "observaciones": observaciones
            }
        )


def registrar_ejecucion(
    fuentes_consultadas,
    documentos_encontrados,
    hallazgos_nuevos,
    estado,
    detalle=""
):
    with engine.begin() as conn:

        conn.execute(
            text(f"""
                INSERT INTO {TABLA_EJECUCIONES}
                (
                    fecha_fin,
                    fuentes_consultadas,
                    documentos_encontrados,
                    hallazgos_nuevos,
                    estado,
                    detalle
                )
                VALUES
                (
                    NOW(),
                    :fuentes,
                    :documentos,
                    :hallazgos,
                    :estado,
                    :detalle
                )
            """),
            {
                "fuentes": fuentes_consultadas,
                "documentos": documentos_encontrados,
                "hallazgos": hallazgos_nuevos,
                "estado": estado,
                "detalle": detalle
            }
        )


def cargar_ultimas_ejecuciones():
    inicializar_tablas_normograma()

    with engine.connect() as conn:
        return pd.read_sql(
            text(f"""
                SELECT *
                FROM {TABLA_EJECUCIONES}
                ORDER BY fecha_inicio DESC
                LIMIT 20
            """),
            conn
        )
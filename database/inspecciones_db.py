
from datetime import date

from sqlalchemy import text

from database.conexion import obtener_motor


engine = obtener_motor()


# ============================================================
# INICIALIZAR TABLAS
# ============================================================

def inicializar_tablas_inspecciones():

    with engine.begin() as conn:

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS public.inspecciones_seguridad (

                id BIGSERIAL PRIMARY KEY,

                codigo VARCHAR(40) UNIQUE NOT NULL,

                tipo VARCHAR(80) NOT NULL,

                fecha DATE NOT NULL,

                area VARCHAR(180) NOT NULL,

                ubicacion VARCHAR(250),

                inspector VARCHAR(180) NOT NULL,

                responsable VARCHAR(180),

                observaciones TEXT,

                estado VARCHAR(30) NOT NULL DEFAULT 'Abierta',

                creado_por VARCHAR(150),

                creado_en TIMESTAMP NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            )
        """))

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS public.inspecciones_items (

                id BIGSERIAL PRIMARY KEY,

                inspeccion_id BIGINT NOT NULL
                    REFERENCES public.inspecciones_seguridad(id)
                    ON DELETE CASCADE,

                criterio TEXT NOT NULL,

                resultado VARCHAR(30) NOT NULL,

                observacion TEXT
            )
        """))

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS public.inspecciones_hallazgos (

                id BIGSERIAL PRIMARY KEY,

                inspeccion_id BIGINT NOT NULL
                    REFERENCES public.inspecciones_seguridad(id)
                    ON DELETE CASCADE,

                descripcion TEXT NOT NULL,

                tipo VARCHAR(40) NOT NULL
                    DEFAULT 'Condición insegura',

                severidad VARCHAR(30) NOT NULL
                    DEFAULT 'Media',

                responsable VARCHAR(180),

                fecha_compromiso DATE,

                estado VARCHAR(30) NOT NULL
                    DEFAULT 'Abierto',

                accion_correctiva TEXT,

                fecha_cierre DATE,

                creado_en TIMESTAMP NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            )
        """))

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS public.inspecciones_evidencias (

                id BIGSERIAL PRIMARY KEY,

                inspeccion_id BIGINT NOT NULL
                    REFERENCES public.inspecciones_seguridad(id)
                    ON DELETE CASCADE,

                hallazgo_id BIGINT
                    REFERENCES public.inspecciones_hallazgos(id)
                    ON DELETE CASCADE,

                nombre_archivo VARCHAR(255) NOT NULL,

                mime_type VARCHAR(100),

                contenido BYTEA NOT NULL,

                descripcion TEXT,

                creado_en TIMESTAMP NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            )
        """))

        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_inspecciones_fecha
            ON public.inspecciones_seguridad(fecha DESC)
        """))

        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_hallazgos_estado
            ON public.inspecciones_hallazgos(estado)
        """))


# ============================================================
# CREAR INSPECCIÓN
# ============================================================

def crear_inspeccion(
    datos,
    items,
    hallazgos,
    evidencias,
    creado_por=None
):

    with engine.begin() as conn:

        inspeccion_id = conn.execute(text("""
            SELECT nextval(
                pg_get_serial_sequence(
                    'public.inspecciones_seguridad',
                    'id'
                )::regclass
            )
        """)).scalar_one()

        codigo = (
            f"INS-{date.today().year}-{int(inspeccion_id):05d}"
        )

        conn.execute(text("""
            INSERT INTO public.inspecciones_seguridad (

                id,
                codigo,
                tipo,
                fecha,
                area,
                ubicacion,
                inspector,
                responsable,
                observaciones,
                estado,
                creado_por

            )

            VALUES (

                :id,
                :codigo,
                :tipo,
                :fecha,
                :area,
                :ubicacion,
                :inspector,
                :responsable,
                :observaciones,
                'Abierta',
                :creado_por

            )
        """), {
            **datos,
            "id": inspeccion_id,
            "codigo": codigo,
            "creado_por": creado_por
        })

        # Guardar lista de verificación.

        for item in items:

            conn.execute(text("""
                INSERT INTO public.inspecciones_items (

                    inspeccion_id,
                    criterio,
                    resultado,
                    observacion

                )

                VALUES (

                    :iid,
                    :criterio,
                    :resultado,
                    :observacion

                )
            """), {
                **item,
                "iid": inspeccion_id
            })

            # Generar hallazgo automáticamente
            # cuando un criterio no cumple.

            if item["resultado"] == "No cumple":

                conn.execute(text("""
                    INSERT INTO public.inspecciones_hallazgos (

                        inspeccion_id,
                        descripcion,
                        tipo,
                        severidad,
                        responsable,
                        fecha_compromiso

                    )

                    VALUES (

                        :iid,
                        :descripcion,
                        'Condición insegura',
                        'Media',
                        :responsable,
                        :fecha_compromiso

                    )
                """), {

                    "iid": inspeccion_id,

                    "descripcion": (
                        item["criterio"]
                        + (
                            ": " + item["observacion"]
                            if item["observacion"]
                            else ""
                        )
                    ),

                    "responsable": datos.get("responsable"),

                    "fecha_compromiso": None
                })

        # Guardar fotografías en PostgreSQL.

        for foto in evidencias:

            conn.execute(text("""
                INSERT INTO public.inspecciones_evidencias (

                    inspeccion_id,
                    nombre_archivo,
                    mime_type,
                    contenido,
                    descripcion

                )

                VALUES (

                    :iid,
                    :nombre,
                    :mime,
                    :contenido,
                    :descripcion

                )
            """), {

                "iid": inspeccion_id,

                **foto
            })

    return inspeccion_id, codigo


# ============================================================
# CONSULTAR INSPECCIONES
# ============================================================

def listar_inspecciones(
    tipo=None,
    estado=None,
    desde=None,
    hasta=None,
    texto_busqueda=None
):

    filtros = []

    params = {}

    if tipo and tipo != "Todos":

        filtros.append("i.tipo = :tipo")

        params["tipo"] = tipo

    if estado and estado != "Todos":

        filtros.append("i.estado = :estado")

        params["estado"] = estado

    if desde:

        filtros.append("i.fecha >= :desde")

        params["desde"] = desde

    if hasta:

        filtros.append("i.fecha <= :hasta")

        params["hasta"] = hasta

    if texto_busqueda:

        filtros.append("""
            (
                i.codigo ILIKE :q
                OR i.area ILIKE :q
                OR i.inspector ILIKE :q
                OR i.ubicacion ILIKE :q
            )
        """)

        params["q"] = f"%{texto_busqueda}%"

    where = (
        "WHERE " + " AND ".join(filtros)
        if filtros else ""
    )

    with engine.connect() as conn:

        return conn.execute(text(f"""
            SELECT

                i.*,

                COUNT(DISTINCT h.id)
                    AS total_hallazgos,

                COUNT(
                    DISTINCT CASE
                        WHEN h.estado <> 'Cerrado'
                        THEN h.id
                    END
                ) AS hallazgos_pendientes

            FROM public.inspecciones_seguridad i

            LEFT JOIN public.inspecciones_hallazgos h

                ON h.inspeccion_id = i.id

            {where}

            GROUP BY i.id

            ORDER BY i.fecha DESC, i.id DESC

        """), params).mappings().all()


# ============================================================
# OBTENER DETALLE
# ============================================================

def obtener_inspeccion(inspeccion_id):

    with engine.connect() as conn:

        inspeccion = conn.execute(text("""
            SELECT *
            FROM public.inspecciones_seguridad
            WHERE id = :id
        """), {
            "id": inspeccion_id
        }).mappings().first()

        items = conn.execute(text("""
            SELECT *
            FROM public.inspecciones_items
            WHERE inspeccion_id = :id
            ORDER BY id
        """), {
            "id": inspeccion_id
        }).mappings().all()

        hallazgos = conn.execute(text("""
            SELECT *
            FROM public.inspecciones_hallazgos
            WHERE inspeccion_id = :id
            ORDER BY id DESC
        """), {
            "id": inspeccion_id
        }).mappings().all()

        evidencias = conn.execute(text("""
            SELECT
                id,
                nombre_archivo,
                mime_type,
                descripcion,
                contenido
            FROM public.inspecciones_evidencias
            WHERE inspeccion_id = :id
            ORDER BY id
        """), {
            "id": inspeccion_id
        }).mappings().all()

    return inspeccion, items, hallazgos, evidencias


# ============================================================
# ACTUALIZAR HALLAZGOS
# ============================================================

def actualizar_hallazgo(
    hallazgo_id,
    estado,
    responsable,
    fecha_compromiso,
    accion_correctiva
):

    with engine.begin() as conn:

        conn.execute(text("""
            UPDATE public.inspecciones_hallazgos

            SET

                estado = :estado,

                responsable = :responsable,

                fecha_compromiso = :fecha,

                accion_correctiva = :accion,

                fecha_cierre = CASE
                    WHEN :estado = 'Cerrado'
                    THEN CURRENT_DATE
                    ELSE NULL
                END

            WHERE id = :id

        """), {

            "id": hallazgo_id,

            "estado": estado,

            "responsable": responsable,

            "fecha": fecha_compromiso,

            "accion": accion_correctiva
        })


# ============================================================
# ACTUALIZAR ESTADO DE INSPECCIÓN
# ============================================================

def actualizar_estado_inspeccion(
    inspeccion_id,
    estado
):

    with engine.begin() as conn:

        conn.execute(text("""
            UPDATE public.inspecciones_seguridad

            SET estado = :estado

            WHERE id = :id
        """), {

            "id": inspeccion_id,

            "estado": estado
        })


# ============================================================
# AGREGAR HALLAZGO ADICIONAL
# ============================================================

def agregar_hallazgo(
    inspeccion_id,
    descripcion,
    tipo,
    severidad,
    responsable,
    fecha_compromiso
):

    with engine.begin() as conn:

        conn.execute(text("""
            INSERT INTO public.inspecciones_hallazgos (

                inspeccion_id,
                descripcion,
                tipo,
                severidad,
                responsable,
                fecha_compromiso

            )

            VALUES (

                :iid,
                :descripcion,
                :tipo,
                :severidad,
                :responsable,
                :fecha

            )
        """), {

            "iid": inspeccion_id,

            "descripcion": descripcion,

            "tipo": tipo,

            "severidad": severidad,

            "responsable": responsable,

            "fecha": fecha_compromiso
        })


# ============================================================
# AGREGAR EVIDENCIA
# ============================================================

def agregar_evidencia(
    inspeccion_id,
    hallazgo_id,
    foto
):

    with engine.begin() as conn:

        conn.execute(text("""
            INSERT INTO public.inspecciones_evidencias (

                inspeccion_id,
                hallazgo_id,
                nombre_archivo,
                mime_type,
                contenido,
                descripcion

            )

            VALUES (

                :iid,
                :hid,
                :nombre,
                :mime,
                :contenido,
                :descripcion

            )
        """), {

            "iid": inspeccion_id,

            "hid": hallazgo_id,

            **foto
        })

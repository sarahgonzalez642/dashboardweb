import copy
import re
import unicodedata

import pandas as pd

TIPO_CAPACITACION = "Capacitación"
TIPO_CHARLA = "Charla"
TIPO_ACTIVIDAD = "Actividad"

DURACION = {TIPO_CAPACITACION: 60, TIPO_CHARLA: 10, TIPO_ACTIVIDAD: 30}

ETIQUETA_PUNTAJE = {
    4: "I · No aceptable",
    3: "II · Alto / control específico",
    2: "III · Mejorable",
    1: "IV · Aceptable",
    0: "Sin nivel detectado",
}


# ============================================================
# UTILIDADES
# ============================================================

def _norm(valor):
    texto = "" if valor is None else str(valor)
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", texto.lower()).strip()


def _vacio(v):
    try:
        if v is None or pd.isna(v):
            return True
    except (TypeError, ValueError):
        pass
    return str(v).strip().lower() in ("", "nan", "none", "null", "nat")


def _txt(v):
    return "" if _vacio(v) else str(v).strip()


def _fmt_id(v):
    t = _txt(v)
    if re.fullmatch(r"\d+\.0+", t):
        t = t.split(".")[0]
    return t


# ============================================================
# DETECCIÓN DE COLUMNAS (la matriz puede tener nombres distintos)
# ============================================================

def detectar_columnas(df):
    nombres = {c: _norm(c) for c in df.columns}

    def buscar(claves, excluir=(), exacto=False):
        res = []
        for col, n in nombres.items():
            if any(x in n for x in excluir):
                continue
            if exacto:
                if n in claves:
                    res.append(col)
            elif any(k in n for k in claves):
                res.append(col)
        return res

    excl_nivel = ("deficiencia", "probabilidad", "exposicion", "consecuencia")
    candidatos = []
    for claves, exacto in (
        (("interpretacion",), False),
        (("aceptabilidad",), False),
        (("nivel de riesgo", "nivel del riesgo"), False),
        (("valoracion del riesgo",), False),
        (("nr",), True),
    ):
        for c in buscar(claves, excluir=excl_nivel, exacto=exacto):
            if c not in candidatos:
                candidatos.append(c)

    peligro = buscar(("descripcion del peligro", "peligro"),
                     excluir=("clasificacion", "efecto", "fuente"))
    if not peligro:
        peligro = buscar(("descripcion",), excluir=("riesgo",))

    return {
        "id": buscar(("id", "item", "n", "no", "n.", "codigo", "consecutivo"), exacto=True),
        "peligro": peligro,
        "riesgo": buscar(("riesgo", "riesgos", "descripcion del riesgo"), exacto=True),
        "clasificacion": buscar(("clasificacion", "tipo de peligro")),
        "efectos": buscar(("efecto", "consecuencia"), excluir=("nivel", "valor")),
        "controles": buscar(("control", "medidas de intervencion")),
        "area": buscar(("proceso", "area", "cargo", "actividad", "tarea", "zona", "sede")),
        "nivel": candidatos,
    }


def puntaje_nivel(valor):
    """Devuelve (puntaje 0-4, texto original). 4 = nivel I (el más grave)."""
    if _vacio(valor):
        return 0, ""
    original = str(valor).strip()
    t = _norm(valor)

    try:
        num = float(original.replace(",", "."))
        if num > 4:                      # NR = NP x NC (GTC-45)
            if num >= 600:
                return 4, original
            if num >= 150:
                return 3, original
            if num >= 40:
                return 2, original
            return 1, original
        return 0, original               # 1-4 es ambiguo, no se interpreta
    except ValueError:
        pass

    if len(t) <= 40:
        m = re.search(r"\b(iv|iii|ii|i)\b", t)
        if m:
            return {"iv": 1, "iii": 2, "ii": 3, "i": 4}[m.group(1)], original

    if "no aceptable" in t and "control" in t:
        return 3, original
    if "no aceptable" in t or re.search(r"inaceptable|critico|muy alto|intolerable", t):
        return 4, original
    if re.search(r"\balto\b|\bimportante\b", t):
        return 3, original
    if re.search(r"mejorable|\bmedio\b|moderado", t):
        return 2, original
    if re.search(r"aceptable|\bbajo\b|tolerable", t):
        return 1, original
    return 0, original


# ============================================================
# CLASIFICACIÓN POR CATEGORÍA DE PELIGRO
# ============================================================

CLAVES_CATEGORIA = [
    ("alturas", ["altura", "andamio", "escalera", "arnes", "linea de vida", "techo",
                 "tejado", "plataforma elevada", "distinto nivel"]),
    ("confinados", ["espacio confinado", "confinado", "tanque", "alcantarilla",
                    "pozo", "atmosfera peligrosa"]),
    ("electrico", ["electric", "tension", "energia", "cortocircuito", "tablero",
                   "cable", "descarga"]),
    ("incendio_explosion", ["incendio", "explosion", "inflamable", "combustible",
                            "fuego", "chispa", "trabajo en caliente", "soldadura"]),
    ("quimico", ["quimic", "gas", "vapor", "polvo", "humo", "solvente", "hidrocarburo",
                 "h2s", "sulfuro", "acido", "sustancia", "liquido", "neblina",
                 "aerosol", "pintura"]),
    ("vial", ["vehiculo", "conduccion", "vial", "transito", "atropell", "colision",
              "carretera", "moto", "volqueta", "camion"]),
    ("publico", ["orden publico", "asalto", "robo", "atraco", "secuestro", "amenaza",
                 "violencia", "terroris", "hurto"]),
    ("mecanico", ["mecanic", "herramienta", "maquinaria", "atrapamiento", "corte",
                  "golpe", "proyeccion", "rotativo", "amputacion", "partes moviles",
                  "esmeril", "pulidora", "taladro", "aplastamiento"]),
    ("biomecanico", ["biomecanic", "postura", "movimiento repetitivo", "repetitiv",
                     "carga", "levantamiento", "manipulacion", "esfuerzo", "ergonom",
                     "posicion", "prolongad", "sedente", "pantalla"]),
    ("fisico", ["fisico", "ruido", "vibracion", "temperatura", "iluminacion",
                "radiacion", "calor", "frio", "presion", "ultravioleta"]),
    ("biologico", ["biologic", "virus", "bacteria", "hongo", "parasito", "picadura",
                   "mordedura", "animal", "serpiente", "insecto", "zancudo", "mosquito"]),
    ("psicosocial", ["psicosocial", "estres", "carga mental", "jornada", "acoso",
                     "fatiga", "turno", "monotonia", "conflicto", "relaciones"]),
    ("natural", ["natural", "sismo", "terremoto", "inundacion", "tormenta", "rayo",
                 "vendaval", "derrumbe", "deslizamiento", "creciente"]),
    ("locativo", ["locativo", "caida", "mismo nivel", "resbal", "tropiez", "piso",
                  "orden y aseo", "superficie", "almacenamiento", "desorden",
                  "irregular", "escalon"]),
]


def clasificar(texto):
    t = _norm(texto)
    mejor, mejor_n = "general", 0
    for cat, claves in CLAVES_CATEGORIA:
        n = sum(1 for k in claves if k in t)
        if n > mejor_n:
            mejor, mejor_n = cat, n
    return mejor


# ============================================================
# BANCO DE CONTENIDO (funciona sin internet ni IA)
# ============================================================

NORMAS_BASE = [
    "Decreto 1072 de 2015 (Decreto Único Reglamentario del Sector Trabajo)",
    "Resolución 0312 de 2019 (Estándares Mínimos del SG-SST)",
    "GTC-45 (identificación de peligros y valoración de riesgos)",
]

EMERGENCIA_BASE = [
    "Mantenga la calma y proteja su integridad.",
    "Suspenda la tarea y dé aviso inmediato al supervisor o a la brigada.",
    "Preste primeros auxilios solo si está capacitado para hacerlo.",
    "Si se activa la evacuación, diríjase al punto de encuentro.",
    "Reporte el incidente en el formato interno de la empresa.",
]

BANCO = {
    "general": {
        "nombre": "Peligros generales",
        "tema": "Identificación de peligros y control de riesgos en el trabajo",
        "conceptos": [
            "Peligro: fuente o situación con potencial de causar daño.",
            "Riesgo: combinación de la probabilidad de un evento y la severidad de sus consecuencias.",
            "Todo trabajador debe reportar actos y condiciones inseguras.",
            "La matriz de peligros orienta las prioridades de control.",
        ],
        "consecuencias": [
            "Lesiones personales y enfermedad laboral.",
            "Incidentes y accidentes de trabajo.",
            "Daños a equipos, instalaciones y al ambiente.",
            "Paradas de operación y sanciones legales.",
        ],
        "controles": [
            "Eliminar o sustituir el peligro cuando sea posible.",
            "Controles de ingeniería: guardas, barreras, ventilación.",
            "Controles administrativos: procedimientos, permisos, capacitación, señalización.",
            "Elementos de protección personal como última barrera.",
        ],
        "epp": [
            "Casco, gafas y calzado de seguridad según la labor.",
            "Guantes adecuados al peligro presente.",
            "Protección auditiva o respiratoria cuando aplique.",
            "Revisar el estado del EPP antes de cada uso.",
        ],
        "practicas": [
            "Realice el análisis de trabajo seguro (ATS) antes de iniciar.",
            "Mantenga orden y aseo en el área.",
            "Siga los procedimientos y permisos de trabajo.",
            "Detenga la tarea si cambian las condiciones.",
        ],
        "actividades": [
            "Inspección del área y los equipos con lista de chequeo.",
            "Señalización y demarcación de la zona de riesgo.",
            "Seguimiento del control en el próximo COPASST / Vigía SST.",
        ],
        "extra_normas": [],
    },
    "alturas": {
        "nombre": "Trabajo en alturas",
        "tema": "Trabajo seguro en alturas y prevención de caídas",
        "conceptos": [
            "Se considera trabajo en alturas toda labor a más de 1,50 m sobre un nivel inferior.",
            "Sistema de protección contra caídas: punto de anclaje, conector, arnés y línea de vida.",
            "Se requiere certificación vigente, permiso de trabajo y aptitud médica.",
            "La caída libre debe prevenirse antes que detenerse.",
        ],
        "consecuencias": [
            "Lesiones graves o fatales por caída.",
            "Caída de objetos sobre personas en el nivel inferior.",
            "Incapacidades permanentes.",
        ],
        "controles": [
            "Medidas de prevención: demarcación, barandas y superficies seguras.",
            "Medidas de protección: arnés, eslinga y anclajes certificados.",
            "Permiso de trabajo en alturas y análisis de riesgos por tarea.",
            "Plan de rescate listo antes de iniciar.",
        ],
        "epp": [
            "Arnés de cuerpo completo con eslinga y absorbedor.",
            "Casco con barbuquejo y calzado antideslizante.",
            "Guantes y gafas de seguridad.",
        ],
        "practicas": [
            "Inspeccione arnés, eslingas y anclajes antes de cada uso.",
            "Mantenga siempre el 100 % de la conexión.",
            "Acordone el área inferior y asegure las herramientas.",
            "No trabaje en alturas con lluvia, viento fuerte o fatiga.",
        ],
        "actividades": [
            "Inspección de equipos de protección contra caídas.",
            "Verificación de puntos de anclaje y líneas de vida.",
            "Simulacro de rescate en alturas.",
        ],
        "extra_normas": ["Resolución 4272 de 2021 (trabajo seguro en alturas)"],
    },
    "confinados": {
        "nombre": "Espacios confinados",
        "tema": "Ingreso seguro a espacios confinados",
        "conceptos": [
            "Espacio con acceso limitado, no diseñado para ocupación continua y con riesgo atmosférico.",
            "Peligros: deficiencia de oxígeno, gases tóxicos o inflamables.",
            "Todo ingreso requiere permiso, medición de gases y vigía externo.",
        ],
        "consecuencias": [
            "Asfixia o intoxicación.",
            "Incendio o explosión.",
            "Atrapamiento y dificultad de rescate.",
        ],
        "controles": [
            "Permiso de ingreso firmado antes de entrar.",
            "Medición continua de oxígeno, LEL y gases tóxicos.",
            "Ventilación forzada y aislamiento de energías.",
            "Vigía permanente y plan de rescate.",
        ],
        "epp": [
            "Equipo de respiración según la atmósfera.",
            "Arnés con línea de rescate.",
            "Detector multigás personal.",
        ],
        "practicas": [
            "No ingrese sin permiso ni sin medición previa.",
            "Mantenga comunicación constante con el vigía.",
            "Nunca intente un rescate sin equipo ni entrenamiento.",
        ],
        "actividades": [
            "Calibración y verificación de detectores de gases.",
            "Simulacro de rescate en espacio confinado.",
            "Revisión de permisos de ingreso diligenciados.",
        ],
        "extra_normas": ["Procedimiento interno de permisos de trabajo de alto riesgo"],
    },
    "electrico": {
        "nombre": "Riesgo eléctrico",
        "tema": "Seguridad eléctrica y bloqueo/etiquetado de energías",
        "conceptos": [
            "El contacto con tensión puede causar electrocución, quemaduras o caídas.",
            "Toda instalación se considera energizada hasta demostrar lo contrario.",
            "Solo personal competente puede intervenir equipos eléctricos.",
        ],
        "consecuencias": [
            "Electrocución y paro cardiorrespiratorio.",
            "Quemaduras por arco eléctrico.",
            "Incendios por cortocircuito.",
        ],
        "controles": [
            "Bloqueo y etiquetado (LOTO) de la energía.",
            "Verificar ausencia de tensión con instrumento adecuado.",
            "Puesta a tierra y distancias de seguridad.",
            "Inspección de cables, tomas y tableros.",
        ],
        "epp": [
            "Guantes dieléctricos y calzado dieléctrico.",
            "Casco clase E y careta contra arco.",
            "Herramientas aisladas.",
        ],
        "practicas": [
            "No improvise conexiones ni use cables deteriorados.",
            "Mantenga tableros cerrados y señalizados.",
            "No manipule equipos eléctricos con las manos mojadas.",
        ],
        "actividades": [
            "Inspección termográfica o visual de tableros.",
            "Revisión de herramientas y extensiones eléctricas.",
            "Verificación de los candados y etiquetas de bloqueo.",
        ],
        "extra_normas": ["RETIE vigente (Reglamento Técnico de Instalaciones Eléctricas)"],
    },
    "incendio_explosion": {
        "nombre": "Incendio y explosión",
        "tema": "Prevención y control de incendios, explosiones y trabajo en caliente",
        "conceptos": [
            "Triángulo del fuego: combustible, oxígeno y fuente de ignición.",
            "Clases de fuego y su agente extintor adecuado.",
            "El trabajo en caliente exige permiso y vigía de fuego.",
        ],
        "consecuencias": [
            "Quemaduras y lesiones por inhalación de humo.",
            "Pérdidas materiales y paradas de operación.",
            "Afectación al ambiente y a terceros.",
        ],
        "controles": [
            "Eliminar fuentes de ignición cerca de inflamables.",
            "Almacenamiento seguro y separado de combustibles.",
            "Extintores señalizados, vigentes y accesibles.",
            "Permiso de trabajo en caliente y vigía de fuego.",
        ],
        "epp": [
            "Ropa de trabajo ignífuga.",
            "Careta, guantes y calzado para soldadura.",
            "Protección respiratoria según los humos.",
        ],
        "practicas": [
            "Conozca la ubicación de extintores y salidas.",
            "Mantenga el área libre de material combustible.",
            "Aplique PASS: halar, apuntar, apretar y barrer.",
        ],
        "actividades": [
            "Inspección mensual de extintores.",
            "Simulacro de evacuación y atención de conato.",
            "Revisión del orden y almacenamiento de inflamables.",
        ],
        "extra_normas": [
            "Decreto 1072 de 2015, art. 2.2.4.6.25 (prevención, preparación y respuesta ante emergencias)"
        ],
    },
    "quimico": {
        "nombre": "Riesgo químico",
        "tema": "Manejo seguro de sustancias químicas (SGA y hojas de seguridad)",
        "conceptos": [
            "Vías de ingreso: inhalación, contacto con piel u ojos e ingestión.",
            "El SGA define pictogramas y etiquetas de peligro.",
            "La hoja de datos de seguridad (HDS) es la guía de manejo.",
        ],
        "consecuencias": [
            "Intoxicaciones agudas o crónicas.",
            "Quemaduras químicas y dermatitis.",
            "Enfermedades respiratorias.",
        ],
        "controles": [
            "Sustituir por productos menos peligrosos.",
            "Ventilación local y envases rotulados.",
            "Kit antiderrames y duchas lavaojos.",
            "Almacenamiento según compatibilidad química.",
        ],
        "epp": [
            "Guantes resistentes al químico específico.",
            "Gafas o careta y delantal.",
            "Respirador con filtro adecuado.",
        ],
        "practicas": [
            "Lea la etiqueta y la HDS antes de usar.",
            "No mezcle sustancias ni cambie de envase sin rotular.",
            "Lávese las manos y no consuma alimentos en el área.",
        ],
        "actividades": [
            "Inventario y rotulado de sustancias químicas.",
            "Verificación de la HDS en el área de trabajo.",
            "Inspección del kit antiderrames y lavaojos.",
        ],
        "extra_normas": ["Decreto 1496 de 2018 (Sistema Globalmente Armonizado)"],
    },
    "vial": {
        "nombre": "Riesgo vial",
        "tema": "Seguridad vial y conducción preventiva",
        "conceptos": [
            "Factores de riesgo vial: humano, vehículo, vía y entorno.",
            "La conducción preventiva anticipa los errores de otros.",
            "Fatiga, velocidad y distracción causan la mayoría de los siniestros.",
        ],
        "consecuencias": [
            "Lesiones graves o fatales.",
            "Daños al vehículo y a terceros.",
            "Sanciones y responsabilidad legal.",
        ],
        "controles": [
            "Inspección preoperacional del vehículo.",
            "Respeto de límites de velocidad y de las pausas de descanso.",
            "Planificación de rutas y horarios.",
            "Prohibido el uso del celular al conducir.",
        ],
        "epp": [
            "Cinturón de seguridad en todo momento.",
            "Casco certificado para motociclistas.",
            "Chaleco reflectivo en carretera.",
        ],
        "practicas": [
            "Mantenga la distancia de seguridad.",
            "Descanse cada dos horas de conducción.",
            "No conduzca con fatiga, sueño o bajo efectos de sustancias.",
        ],
        "actividades": [
            "Revisión preoperacional documentada.",
            "Control de velocidad y rutas de la flota.",
            "Verificación de licencias y documentos al día.",
        ],
        "extra_normas": [
            "Ley 1503 de 2011 (Plan Estratégico de Seguridad Vial)",
            "Resolución 1565 de 2014 (guía metodológica del PESV)",
        ],
    },
    "publico": {
        "nombre": "Orden público",
        "tema": "Prevención de riesgos de orden público y autoprotección",
        "conceptos": [
            "Riesgos: hurto, asalto, amenazas, bloqueos y alteraciones de orden público.",
            "La autoprotección reduce la exposición.",
            "Reportar de forma oportuna protege al equipo.",
        ],
        "consecuencias": [
            "Lesiones físicas y afectación psicológica.",
            "Pérdida de equipos o información.",
            "Retrasos o suspensión de la operación.",
        ],
        "controles": [
            "Evaluar la ruta y el contexto antes de desplazarse.",
            "Protocolo de comunicación y reporte permanente.",
            "Evitar horarios y zonas de riesgo.",
            "Coordinar con el cliente y las autoridades.",
        ],
        "epp": [
            "Identificación visible solo cuando sea necesario.",
            "Equipo de comunicación cargado.",
            "Kit de emergencia en el vehículo.",
        ],
        "practicas": [
            "No exhiba objetos de valor.",
            "Informe su ruta y horario a la base.",
            "Ante una amenaza, no oponga resistencia y priorice la vida.",
        ],
        "actividades": [
            "Revisión del mapa de riesgos de las rutas.",
            "Prueba del protocolo de comunicación.",
            "Socialización de contactos de emergencia.",
        ],
        "extra_normas": [],
    },
    "mecanico": {
        "nombre": "Riesgo mecánico",
        "tema": "Uso seguro de herramientas, equipos y maquinaria",
        "conceptos": [
            "Peligros: atrapamiento, corte, proyección de partículas y golpes.",
            "Las guardas son la principal barrera.",
            "Solo personal autorizado opera la maquinaria.",
        ],
        "consecuencias": [
            "Amputaciones y heridas.",
            "Lesiones oculares por proyección.",
            "Fracturas y contusiones.",
        ],
        "controles": [
            "Guardas y paradas de emergencia funcionales.",
            "Bloqueo de energía durante el mantenimiento.",
            "Inspección previa de herramientas.",
            "Procedimiento de operación segura.",
        ],
        "epp": [
            "Gafas y careta de seguridad.",
            "Guantes según la tarea; no usar con partes rotativas.",
            "Calzado de seguridad y protección auditiva.",
        ],
        "practicas": [
            "No retire las guardas de protección.",
            "Evite ropa suelta, cabello largo y accesorios.",
            "Use la herramienta solo para lo que fue diseñada.",
        ],
        "actividades": [
            "Inspección de guardas y paradas de emergencia.",
            "Revisión del estado de las herramientas manuales.",
            "Verificación del bloqueo durante el mantenimiento.",
        ],
        "extra_normas": [],
    },
    "biomecanico": {
        "nombre": "Riesgo biomecánico",
        "tema": "Higiene postural, manipulación manual de cargas y pausas activas",
        "conceptos": [
            "Factores: postura, fuerza, repetición y duración.",
            "Los desórdenes musculoesqueléticos se desarrollan de forma gradual.",
            "La técnica correcta reduce la carga sobre la columna.",
        ],
        "consecuencias": [
            "Lumbalgias y hernias discales.",
            "Síndrome del túnel del carpo y tendinitis.",
            "Fatiga y ausentismo.",
        ],
        "controles": [
            "Ayudas mecánicas para el levantamiento.",
            "Rotación de tareas y pausas activas.",
            "Ajuste ergonómico del puesto.",
            "Límites de peso y manejo en equipo.",
        ],
        "epp": [
            "Calzado de seguridad.",
            "Guantes antideslizantes.",
            "Faja solo bajo indicación médica.",
        ],
        "practicas": [
            "Flexione las rodillas y mantenga la espalda recta.",
            "Acerque la carga al cuerpo.",
            "Evite giros del tronco con carga.",
            "Pida ayuda cuando el peso sea excesivo.",
        ],
        "actividades": [
            "Programa de pausas activas de 10 minutos.",
            "Evaluación ergonómica del puesto.",
            "Demostración de técnica de levantamiento.",
        ],
        "extra_normas": ["Guías de Atención Integral de SST (GATISST) del Ministerio del Trabajo"],
    },
    "fisico": {
        "nombre": "Riesgo físico",
        "tema": "Control de riesgos físicos: ruido, temperatura, iluminación y vibración",
        "conceptos": [
            "Agentes: ruido, vibración, temperaturas extremas, radiación e iluminación.",
            "La exposición prolongada genera daño acumulativo.",
            "Se controla en la fuente, en el medio y en la persona.",
        ],
        "consecuencias": [
            "Hipoacusia neurosensorial.",
            "Estrés térmico y deshidratación.",
            "Fatiga visual y lesiones por vibración.",
        ],
        "controles": [
            "Encerramiento o mantenimiento de la fuente de ruido.",
            "Pausas, hidratación y sombra en calor.",
            "Mejoras de iluminación.",
            "Rotación para limitar la exposición.",
        ],
        "epp": [
            "Protección auditiva de inserción o copa.",
            "Gafas con filtro UV y ropa adecuada al clima.",
            "Guantes antivibración si aplica.",
        ],
        "practicas": [
            "Use la protección auditiva en áreas señalizadas.",
            "Hidrátese con frecuencia en calor.",
            "Reporte la mala iluminación.",
        ],
        "actividades": [
            "Mediciones ocupacionales (ruido, iluminación).",
            "Revisión de la señalización de áreas ruidosas.",
            "Programa de hidratación en calor.",
        ],
        "extra_normas": ["Resolución 1792 de 1990 (límites de exposición a ruido)"],
    },
    "biologico": {
        "nombre": "Riesgo biológico",
        "tema": "Prevención de riesgos biológicos y por fauna en campo",
        "conceptos": [
            "Agentes: virus, bacterias, hongos, parásitos y animales ponzoñosos.",
            "En campo, las picaduras y mordeduras son frecuentes.",
            "La higiene y la vacunación son medidas clave.",
        ],
        "consecuencias": [
            "Enfermedades infecciosas y tropicales.",
            "Reacciones alérgicas o envenenamientos.",
            "Incapacidades prolongadas.",
        ],
        "controles": [
            "Esquema de vacunación al día.",
            "Control de plagas y manejo de residuos.",
            "Repelente y ropa que cubra la piel.",
            "Botiquín y suero antiofídico según la zona.",
        ],
        "epp": [
            "Botas altas y pantalón largo.",
            "Guantes y repelente.",
            "Mascarilla según el agente.",
        ],
        "practicas": [
            "Revise el terreno antes de caminar o sentarse.",
            "Lave sus manos con frecuencia.",
            "Ante una mordedura, no haga torniquetes y acuda de inmediato al servicio médico.",
        ],
        "actividades": [
            "Verificación del esquema de vacunación.",
            "Inspección del botiquín y de los medios de evacuación médica.",
            "Control de plagas en campamentos y oficinas.",
        ],
        "extra_normas": [],
    },
    "psicosocial": {
        "nombre": "Riesgo psicosocial",
        "tema": "Prevención del riesgo psicosocial y manejo del estrés laboral",
        "conceptos": [
            "Factores intralaborales, extralaborales e individuales.",
            "El estrés sostenido afecta la salud y el desempeño.",
            "La comunicación y el apoyo del equipo protegen.",
        ],
        "consecuencias": [
            "Estrés, ansiedad y fatiga.",
            "Conflictos laborales y ausentismo.",
            "Mayor probabilidad de accidentes.",
        ],
        "controles": [
            "Organización de turnos y cargas de trabajo.",
            "Canales de comunicación y de atención de quejas.",
            "Programas de bienestar y pausas.",
            "Seguimiento con la batería de riesgo psicosocial.",
        ],
        "epp": [
            "No aplica EPP físico.",
            "Espacios de descanso adecuados.",
            "Acompañamiento profesional cuando se requiera.",
        ],
        "practicas": [
            "Exprese sus inquietudes de forma oportuna.",
            "Respete los tiempos de descanso.",
            "Promueva el trato respetuoso.",
        ],
        "actividades": [
            "Actividad de pausa y manejo del estrés.",
            "Encuesta rápida de clima laboral.",
            "Revisión de la carga y los turnos de trabajo.",
        ],
        "extra_normas": [
            "Resolución 2646 de 2008 (factores de riesgo psicosocial)",
            "Resolución 2404 de 2019 (batería de riesgo psicosocial)",
        ],
    },
    "natural": {
        "nombre": "Fenómenos naturales",
        "tema": "Preparación ante fenómenos naturales y respuesta a emergencias",
        "conceptos": [
            "Amenazas: sismos, tormentas eléctricas, inundaciones y deslizamientos.",
            "La preparación reduce la vulnerabilidad.",
            "Conocer rutas y puntos de encuentro salva vidas.",
        ],
        "consecuencias": [
            "Lesiones y atrapamientos.",
            "Daños a instalaciones y pérdida de operación.",
            "Aislamiento de las cuadrillas en campo.",
        ],
        "controles": [
            "Plan de emergencias con rutas de evacuación.",
            "Monitoreo de alertas meteorológicas.",
            "Suspender tareas expuestas ante tormenta eléctrica.",
            "Brigada de emergencias entrenada.",
        ],
        "epp": [
            "Kit de emergencia y botiquín.",
            "Elementos de comunicación de respaldo.",
            "Ropa adecuada al clima.",
        ],
        "practicas": [
            "Identifique las rutas de evacuación y los puntos de encuentro.",
            "Durante un sismo, proteja su cabeza y aléjese de estructuras inestables.",
            "En tormenta eléctrica, busque refugio y evite zonas abiertas.",
        ],
        "actividades": [
            "Simulacro de evacuación.",
            "Revisión de las rutas y la señalización de emergencia.",
            "Verificación del kit y de los contactos de emergencia.",
        ],
        "extra_normas": [],
    },
    "locativo": {
        "nombre": "Condiciones locativas",
        "tema": "Orden, aseo y prevención de caídas al mismo nivel",
        "conceptos": [
            "Peligros: pisos húmedos, desniveles, obstáculos y mal almacenamiento.",
            "El orden y el aseo son una medida de control permanente.",
            "Una caída al mismo nivel también puede causar lesiones graves.",
        ],
        "consecuencias": [
            "Esguinces, fracturas y contusiones.",
            "Golpes por objetos mal almacenados.",
            "Incapacidades por accidentes evitables.",
        ],
        "controles": [
            "Programa de orden y aseo (5S).",
            "Señalización de pisos húmedos y desniveles.",
            "Iluminación y pasillos despejados.",
            "Almacenamiento seguro y estable.",
        ],
        "epp": [
            "Calzado antideslizante.",
            "Ropa que no obstaculice el movimiento.",
            "Guantes para manipular materiales.",
        ],
        "practicas": [
            "No deje materiales en pasillos ni escaleras.",
            "Use pasamanos y no corra.",
            "Limpie o señalice de inmediato los derrames.",
        ],
        "actividades": [
            "Inspección de orden y aseo (5S) por áreas.",
            "Demarcación de pasillos y zonas de almacenamiento.",
            "Reparación o señalización de pisos defectuosos.",
        ],
        "extra_normas": [],
    },
}

for _cat, _datos in BANCO.items():
    _datos.setdefault("emergencia", list(EMERGENCIA_BASE))
    _datos["normas"] = NORMAS_BASE + _datos.get("extra_normas", [])

NOMBRE_CATEGORIA = {k: v["nombre"] for k, v in BANCO.items()}

CATEGORIAS_CAPACITACION_OBLIGATORIA = {
    "alturas", "confinados", "electrico", "incendio_explosion", "quimico",
}


# ============================================================
# ANÁLISIS DE LA MATRIZ
# ============================================================

def analizar_matriz(df):
    """Devuelve (items, columnas_detectadas). Cada item es un riesgo de la matriz."""
    cols = detectar_columnas(df)
    items = []

    for idx, fila in df.iterrows():

        def val(lista):
            for c in lista:
                try:
                    t = _txt(fila[c])
                except Exception:
                    t = ""
                if t:
                    return t
            return ""

        peligro = val(cols["peligro"])
        riesgo = val(cols["riesgo"])
        clasif = val(cols["clasificacion"])
        efectos = val(cols["efectos"])
        controles = val(cols["controles"])
        area = val(cols["area"])

        puntaje, nivel_txt = 0, ""
        for c in cols["nivel"]:
            p, et = puntaje_nivel(fila[c])
            if p:
                puntaje, nivel_txt = p, et
                break

        partes = [x for x in (peligro, riesgo, clasif, efectos) if x]
        if not partes:
            partes = [
                str(v).strip() for v in fila.tolist()
                if isinstance(v, str) and len(v.strip()) > 3
            ][:4]

        texto = " | ".join(partes)
        titulo = peligro or riesgo or (partes[0] if partes else f"Registro {idx}")
        ref = _fmt_id(fila[cols["id"][0]]) if cols["id"] else ""
        ref = ref or f"fila-{idx}"

        items.append({
            "ref": ref,
            "idx": idx,
            "titulo": titulo,
            "texto": texto or titulo,
            "nivel_txt": nivel_txt,
            "puntaje": puntaje,
            "categoria": clasificar(texto + " " + clasif),
            "controles": controles,
            "area": area,
        })

    return items, cols


# ============================================================
# RECOMENDACIÓN
# ============================================================

def recomendar(item):
    p = item["puntaje"]
    cat = item["categoria"]
    banco = BANCO.get(cat, BANCO["general"])
    nivel = ETIQUETA_PUNTAJE.get(p, "")

    if p >= 3:
        tipo = TIPO_CAPACITACION
        motivo = (f"El riesgo está en nivel {nivel}: requiere intervención prioritaria y "
                  f"formación formal con registro de asistencia.")
    elif p == 2:
        if cat in CATEGORIAS_CAPACITACION_OBLIGATORIA:
            tipo = TIPO_CAPACITACION
            motivo = (f"Nivel {nivel}, pero la categoría «{banco['nombre']}» es de alto "
                      f"potencial de daño y exige capacitación formal.")
        else:
            tipo = TIPO_CHARLA
            motivo = (f"Nivel {nivel}: es suficiente una charla corta de refuerzo "
                      f"(5-10 min) y seguimiento del control.")
    elif p == 1:
        tipo = TIPO_ACTIVIDAD
        motivo = (f"Nivel {nivel}: riesgo aceptable. Basta una actividad de "
                  f"verificación o mantenimiento del control.")
    else:
        tipo = TIPO_CHARLA
        motivo = ("No se detectó el nivel de riesgo. Se recomienda una charla mientras "
                  "se completa la valoración en la matriz.")

    return {
        "tipo": tipo,
        "tema": banco["tema"],
        "justificacion": motivo,
        "duracion": DURACION[tipo],
        "categoria": cat,
        "nombre_categoria": banco["nombre"],
    }


# ============================================================
# CONTENIDO (banco + mejora opcional con IA local)
# ============================================================

def construir_contenido(item, tema=None, usar_ia=False):
    base = copy.deepcopy(BANCO.get(item["categoria"], BANCO["general"]))
    base["tema"] = tema or base["tema"]
    base["objetivo"] = (
        f"Que los participantes reconozcan el peligro de {base['nombre'].lower()} presente "
        f"en sus actividades y apliquen las medidas de control para prevenir incidentes."
    )
    base["riesgo_descripcion"] = item["texto"]
    base["controles_actuales"] = item.get("controles", "")
    base["area"] = item.get("area", "")

    aviso = ""
    if usar_ia:
        try:
            _mejorar_con_ia(item, base)
        except Exception as e:
            aviso = f"No se pudo usar la IA local ({e}). Se usó el contenido base."
    return base, aviso


def _mejorar_con_ia(item, contenido):
    from agente_legal.ollama_client import (
        verificar_ollama, _generar, _interpretar_json,
    )

    verificar_ollama()

    prompt = (
        "Eres un profesional HSEQ en Colombia. Redacta contenido breve y claro para una "
        "capacitación que mitigue el siguiente riesgo de una matriz GTC-45.\n"
        "No inventes normas, números ni cifras. Usa español de Colombia, frases cortas.\n\n"
        f"RIESGO: {item['texto'][:600]}\n"
        f"NIVEL: {item['nivel_txt'] or 'no definido'}\n"
        f"CATEGORÍA: {contenido['nombre']}\n"
        f"TEMA: {contenido['tema']}\n\n"
        "Responde SOLO con JSON válido con estas claves: "
        '"objetivo" (texto), "conceptos", "consecuencias", "controles", "practicas", '
        '"emergencia" (cada una es una lista de 3 a 5 frases cortas).'
    )

    datos = _interpretar_json(_generar(prompt))
    if not isinstance(datos, dict):
        raise ValueError("respuesta inesperada")

    for clave in ("conceptos", "consecuencias", "controles", "practicas", "emergencia"):
        v = datos.get(clave)
        if isinstance(v, list):
            limpio = [str(x).strip() for x in v if str(x).strip()][:6]
            if len(limpio) >= 3:
                contenido[clave] = limpio

    obj = datos.get("objetivo")
    if isinstance(obj, str) and len(obj.strip()) > 20:
        contenido["objetivo"] = obj.strip()


# ============================================================
# GUION DE CHARLA Y PASOS DE ACTIVIDAD (texto en markdown)
# ============================================================

def texto_charla(c):
    puntos = (c["conceptos"][:1] + c["controles"][:2] + c["practicas"][:1])
    lista = "\n".join(f"- {p}" for p in puntos)
    return (
        f"**Tema:** {c['tema']}  \n**Duración:** 5 a 10 minutos\n\n"
        f"**1. Apertura (1 min):** saludo y presentación del tema. Explique por qué se "
        f"eligió: *{c['riesgo_descripcion'][:200]}*\n\n"
        f"**2. Puntos clave (5 min):**\n{lista}\n\n"
        f"**3. Pregunta al grupo (2 min):** ¿Dónde han visto este peligro en su trabajo "
        f"y qué hacen para controlarlo?\n\n"
        f"**4. Compromiso (1 min):** cada persona menciona una acción concreta. "
        f"Registre la asistencia."
    )


def pasos_actividad(c):
    pasos = "\n".join(f"{i}. {a}" for i, a in enumerate(c["actividades"], 1))
    return (
        f"**Actividad de mitigación:** {c['tema']}\n\n{pasos}\n\n"
        f"**Evidencia:** registro fotográfico o lista de chequeo diligenciada.  \n"
        f"**Cierre:** reporte el resultado al COPASST / Vigía SST."
    )
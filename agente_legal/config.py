import os


# ---------------------------------------------------------------------------
# OLLAMA
# ---------------------------------------------------------------------------

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

# Segundos de espera ENTRE fragmentos de respuesta (se usa streaming, así que
# no es el tiempo total de la respuesta). Si tu equipo es lento (sin GPU),
# súbelo con la variable de entorno OLLAMA_TIMEOUT_LECTURA.
OLLAMA_TIMEOUT_CONEXION = 10
OLLAMA_TIMEOUT_LECTURA = int(os.getenv("OLLAMA_TIMEOUT_LECTURA", "600"))

# Ventana de contexto y tope de tokens de salida. Con lotes pequeños basta
# 4096; más contexto = más RAM y más lento.
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "4096"))
OLLAMA_NUM_PREDICT = int(os.getenv("OLLAMA_NUM_PREDICT", "2048"))

# Mantiene el modelo cargado en memoria entre llamadas (evita recargarlo).
OLLAMA_KEEP_ALIVE = os.getenv("OLLAMA_KEEP_ALIVE", "30m")


# ---------------------------------------------------------------------------
# CONTROL DE CARGA
# ---------------------------------------------------------------------------

# Cuántos enlaces se envían al modelo por llamada.
LOTE_ENLACES = int(os.getenv("LOTE_ENLACES", "10"))

# Máximo de enlaces (ya filtrados) que se analizan por fuente en cada corrida.
MAX_ENLACES_POR_FUENTE = int(os.getenv("MAX_ENLACES_POR_FUENTE", "40"))

# Si es True, se descartan (antes de llamar al modelo) los enlaces cuya fecha
# o año detectado es anterior a la fecha de corte (DIAS_REVISION).
FILTRAR_POR_FECHA = True

# Si un lote falla N veces seguidas en una fuente, se abandona esa fuente.
MAX_ERRORES_SEGUIDOS_OLLAMA = 2


# ---------------------------------------------------------------------------
# DESCARGA WEB
# ---------------------------------------------------------------------------

TIMEOUT_DESCARGA = 45

# Muchos portales .gov.co no envían la cadena completa de certificados
# (falta el certificado intermedio) y Python lo rechaza con
# CERTIFICATE_VERIFY_FAILED aunque el navegador sí abra la página.
#
# Se intenta SIEMPRE primero con verificación SSL normal (usando el almacén
# de certificados de Windows si está instalado el paquete "truststore").
# Solo si falla y el dominio termina en alguno de estos sufijos, se reintenta
# sin verificar. Es información pública de solo lectura y no se envía ninguna
# credencial. Para desactivarlo: PERMITIR_SSL_RELAJADO = False
PERMITIR_SSL_RELAJADO = True
SUFIJOS_SSL_RELAJADO = (".gov.co",)


# ---------------------------------------------------------------------------
# PERFIL DE LA EMPRESA
# ---------------------------------------------------------------------------

# Puedes modificar estas palabras según las actividades reales de la empresa.
# Se buscan como palabra completa y sin importar tildes/mayúsculas.

PALABRAS_CLAVE = [
    "seguridad y salud en el trabajo",
    "sg-sst",
    "sst",
    "riesgos laborales",
    "trabajo",
    "empleadores",
    "trabajadores",
    "contratistas",
    "seguridad industrial",
    "salud ocupacional",
    "ambiente",
    "ambiental",
    "residuos",
    "residuos peligrosos",
    "vertimientos",
    "emisiones",
    "licencia ambiental",
    "hidrocarburos",
    "petróleo",
    "gas",
    "combustibles",
    "hseq",
    "emergencias",
    "epp",
    "elementos de protección personal",
    "capacitación",
    "minería",
    "transporte",
]


TIPOS_NORMA = [
    "LEY",
    "DECRETO",
    "RESOLUCIÓN",
    "CIRCULAR",
    "ACUERDO",
    "DIRECTIVA",
    "ACTO ADMINISTRATIVO",
]


DIAS_REVISION = 7


USER_AGENT = (
    "JYM-Vigilancia-Normativa/1.0 "
    "(sistema interno de vigilancia normativa)"
)
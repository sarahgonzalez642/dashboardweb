import re
import unicodedata
import warnings
from datetime import date
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.exceptions import InsecureRequestWarning
from urllib3.util.retry import Retry

from agente_legal.config import (
    USER_AGENT,
    TIMEOUT_DESCARGA,
    PERMITIR_SSL_RELAJADO,
    SUFIJOS_SSL_RELAJADO,
)


# Usa el almacén de certificados de Windows (resuelve la mayoría de los
# errores CERTIFICATE_VERIFY_FAILED). Es opcional: pip install truststore
try:
    import truststore

    truststore.inject_into_ssl()
except Exception:
    pass


PATRON_NORMATIVO = re.compile(
    r"\b("
    r"ley|decreto|resolución|resolucion|"
    r"circular|acuerdo|directiva|acto administrativo"
    r")\b",
    re.IGNORECASE
)

MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4,
    "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "septiembre": 9, "setiembre": 9, "octubre": 10,
    "noviembre": 11, "diciembre": 12,
}

PATRON_FECHA_ISO = re.compile(r"\b(20\d{2}|19\d{2})-(\d{1,2})-(\d{1,2})\b")
PATRON_FECHA_LATINA = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](20\d{2}|19\d{2})\b")
PATRON_FECHA_LARGA = re.compile(
    r"\b(\d{1,2})\s+de\s+([a-záéíóú]+)\s+de\s+(20\d{2}|19\d{2})\b",
    re.IGNORECASE
)
PATRON_ANIO = re.compile(r"\b(20\d{2}|19\d{2})\b")


def sin_tildes(texto):
    texto = unicodedata.normalize("NFD", texto or "")
    return "".join(c for c in texto if unicodedata.category(c) != "Mn").lower()


# ---------------------------------------------------------------------------
# DESCARGA
# ---------------------------------------------------------------------------

def _crear_sesion():
    reintentos = Retry(
        total=2,
        backoff_factor=1,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
    )

    sesion = requests.Session()
    sesion.mount("https://", HTTPAdapter(max_retries=reintentos))
    sesion.mount("http://", HTTPAdapter(max_retries=reintentos))
    sesion.headers.update({"User-Agent": USER_AGENT})

    return sesion


def _ssl_relajado_permitido(url):
    if not PERMITIR_SSL_RELAJADO:
        return False

    host = (urlparse(url).hostname or "").lower()

    return host.endswith(tuple(SUFIJOS_SSL_RELAJADO))


def descargar_pagina(url):

    sesion = _crear_sesion()

    try:
        respuesta = sesion.get(url, timeout=TIMEOUT_DESCARGA)

    except requests.exceptions.SSLError:

        if not _ssl_relajado_permitido(url):
            raise

        print(
            "[AGENTE][AVISO] Certificado SSL incompleto en "
            f"{urlparse(url).hostname}; reintentando sin verificar "
            "(sitio oficial .gov.co, solo lectura)."
        )

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", InsecureRequestWarning)
            respuesta = sesion.get(
                url,
                timeout=TIMEOUT_DESCARGA,
                verify=False
            )

    respuesta.raise_for_status()

    # requests asume ISO-8859-1 cuando el servidor no declara charset,
    # lo que daña tildes y eñes. Se corrige con la detección automática.
    if not respuesta.encoding or respuesta.encoding.lower() == "iso-8859-1":
        respuesta.encoding = respuesta.apparent_encoding or "utf-8"

    return respuesta.text


# ---------------------------------------------------------------------------
# EXTRACCIÓN
# ---------------------------------------------------------------------------

def _contexto_del_enlace(enlace):
    """Texto de la fila/ítem donde está el enlace (si es corto y específico)."""

    candidatos = [
        enlace.find_parent(["tr", "li", "article"]),
        enlace.parent,
    ]

    for contenedor in candidatos:

        if contenedor is None:
            continue

        texto = contenedor.get_text(" ", strip=True)

        if 0 < len(texto) <= 500:
            return texto

    return ""


def extraer_contenido(url):

    html = descargar_pagina(url)

    soup = BeautifulSoup(html, "html.parser")

    for elemento in soup(["script", "style", "noscript", "svg"]):
        elemento.decompose()

    # Menús y pies de página generan mucho ruido ("Decretos", "Resoluciones"...).
    for elemento in soup(["nav", "footer", "header"]):
        elemento.decompose()

    texto = soup.get_text("\n", strip=True)

    enlaces = []
    vistos = set()

    for enlace in soup.find_all("a", href=True):

        href = (enlace.get("href") or "").strip()

        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue

        url_absoluta = urljoin(url, href)

        if url_absoluta in vistos:
            continue

        titulo = enlace.get_text(" ", strip=True)
        contexto = _contexto_del_enlace(enlace)

        base = f"{titulo} {contexto}"

        # Debe nombrar un tipo de norma Y llevar algún número
        # (descarta entradas de menú como "Decretos" o "Normatividad").
        if not PATRON_NORMATIVO.search(base):
            continue

        if not re.search(r"\d", base):
            continue

        if len(titulo) < 8:
            titulo = contexto[:200] or titulo

        if not titulo:
            continue

        vistos.add(url_absoluta)

        enlaces.append({
            "titulo": titulo[:300],
            "url": url_absoluta,
            "contexto": contexto[:500],
        })

    return {
        "texto": texto[:20000],
        "enlaces": enlaces,
    }


# ---------------------------------------------------------------------------
# FECHAS Y PRIORIZACIÓN (se hacen en Python: es más rápido y más fiable
# que pedirle al modelo que compare fechas)
# ---------------------------------------------------------------------------

def fecha_mas_reciente(texto):
    """
    Devuelve (fecha_o_None, anio_o_None) con lo más reciente que aparezca
    en el texto. fecha es un datetime.date si se encontró una fecha completa.
    """

    fechas = []

    for m in PATRON_FECHA_ISO.finditer(texto):
        fechas.append((int(m.group(1)), int(m.group(2)), int(m.group(3))))

    for m in PATRON_FECHA_LATINA.finditer(texto):
        fechas.append((int(m.group(3)), int(m.group(2)), int(m.group(1))))

    for m in PATRON_FECHA_LARGA.finditer(texto):
        mes = MESES.get(sin_tildes(m.group(2)))
        if mes:
            fechas.append((int(m.group(3)), mes, int(m.group(1))))

    validas = []

    for anio, mes, dia in fechas:
        try:
            validas.append(date(anio, mes, dia))
        except ValueError:
            continue

    anios = [int(x) for x in PATRON_ANIO.findall(texto)]

    return (
        max(validas) if validas else None,
        max(anios) if anios else None,
    )


def es_anterior_a_corte(enlace, fecha_corte):
    """True solo si hay certeza de que la norma es anterior a la fecha de corte."""

    texto = f"{enlace['titulo']} {enlace.get('contexto', '')}"

    fecha, anio = fecha_mas_reciente(texto)

    if fecha:
        return fecha < fecha_corte

    if anio:
        return anio < fecha_corte.year

    return False


def puntaje_palabras_clave(enlace, palabras_clave):
    texto = sin_tildes(f"{enlace['titulo']} {enlace.get('contexto', '')}")

    puntaje = 0

    for palabra in palabras_clave:
        patron = r"\b" + re.escape(sin_tildes(palabra)) + r"\b"
        if re.search(patron, texto):
            puntaje += 1

    return puntaje



def fuera_de_rango(enlace, fecha_desde, fecha_hasta):
    """
    True solo si hay certeza de que la norma queda FUERA del rango
    [fecha_desde, fecha_hasta] (ambas son datetime.date).

    - Si el texto trae una fecha completa, se compara contra el rango exacto.
    - Si solo trae un año, se descarta unicamente si ese año no toca el rango.
    - Si no se detecta ninguna fecha, NO se descarta (se deja que el modelo
      y la revision humana decidan).
    """

    texto = f"{enlace['titulo']} {enlace.get('contexto', '')}"

    fecha, anio = fecha_mas_reciente(texto)

    if fecha:
        return fecha < fecha_desde or fecha > fecha_hasta

    if anio:
        return anio < fecha_desde.year or anio > fecha_hasta.year

    return False
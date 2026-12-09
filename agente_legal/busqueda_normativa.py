
from urllib.parse import quote_plus, urlparse, parse_qs, unquote

import requests
from bs4 import BeautifulSoup


TIMEOUT = (10, 25)

CABECERAS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "es-CO,es;q=0.9,en;q=0.7",
}

DOMINIOS_OFICIALES = (
    "suin-juriscol.gov.co",
    "funcionpublica.gov.co",
    "gov.co",
    "mintrabajo.gov.co",
    "minsalud.gov.co",
    "minambiente.gov.co",
    "minenergia.gov.co",
    "mininterior.gov.co",
    "mintransporte.gov.co",
    "minhacienda.gov.co",
    " dian.gov.co",
    "sic.gov.co",
    "anla.gov.co",
    "anm.gov.co",
    "anh.gov.co",
    "dimar.mil.co",
    "ins.gov.co",
    "sic.gov.co",
    "consejodeestado.gov.co",
    "corteconstitucional.gov.co",
    "secretariasenado.gov.co",
    "senado.gov.co",
    "camara.gov.co",
    "presidencia.gov.co",
    "minjusticia.gov.co",
    "mineducacion.gov.co",
    "mincomercio.gov.co",
    "superfinanciera.gov.co",
    "dane.gov.co",
    "dnp.gov.co",
    "ideam.gov.co",
    "colombia.compensar.com",
)

MAX_RESULTADOS = 12
MAX_CARACTERES_PREVIA = 7000


def _es_oficial(url):
    """Comprueba si el dominio pertenece a la lista prioritaria."""
    try:
        dominio = (urlparse(url).hostname or "").lower()
        dominio = dominio.removeprefix("www.")

        return any(
            dominio == oficial.strip()
            or dominio.endswith("." + oficial.strip())
            for oficial in DOMINIOS_OFICIALES
        )
    except Exception:
        return False


def _normalizar_url(url):
    """Desenvuelve enlaces de DuckDuckGo y elimina fragmentos."""
    if not url:
        return ""

    if url.startswith("//"):
        url = "https:" + url

    if url.startswith("/"):
        return ""

    try:
        partes = urlparse(url)

        if "duckduckgo.com" in (partes.hostname or ""):
            destino = parse_qs(partes.query).get("uddg", [""])[0]
            if destino:
                url = unquote(destino)

        partes = urlparse(url)

        if partes.scheme not in ("http", "https"):
            return ""

        return partes._replace(fragment="").geturl()

    except Exception:
        return ""



def _buscar_duckduckgo(consulta, limite=MAX_RESULTADOS):
    """
    Intenta buscar con DuckDuckGo y Bing.
    Si un buscador no funciona, intenta el siguiente.
    """
    resultados = []
    errores = []

    buscadores = [
        {
            "nombre": "DuckDuckGo",
            "url": "https://html.duckduckgo.com/html/",
            "params": {"q": consulta},
        },
        {
            "nombre": "Bing",
            "url": "https://www.bing.com/search",
            "params": {"q": consulta, "count": limite},
        },
    ]

    for buscador in buscadores:
        try:
            respuesta = requests.get(
                buscador["url"],
                params=buscador["params"],
                headers=CABECERAS,
                timeout=TIMEOUT,
            )
            respuesta.raise_for_status()

            soup = BeautifulSoup(
                respuesta.text,
                "html.parser",
            )

            encontrados = []

            if buscador["nombre"] == "DuckDuckGo":
                bloques = soup.select(
                    ".result, .results_links"
                )

                # Algunos resultados pueden no tener
                # el contenedor esperado.
                enlaces = []

                for bloque in bloques:
                    enlace = bloque.select_one(
                        "a.result__a, "
                        ".result__title a, "
                        "a.result-link"
                    )

                    if enlace:
                        enlaces.append(
                            (bloque, enlace)
                        )

                # Alternativa para estructuras distintas.
                if not enlaces:
                    for enlace in soup.select(
                        "a.result__a, "
                        ".result__title a"
                    ):
                        enlaces.append(
                            (enlace.parent, enlace)
                        )

                for bloque, enlace in enlaces:
                    url = _normalizar_url(
                        enlace.get("href", "")
                    )
                    titulo = enlace.get_text(
                        " ", strip=True
                    )

                    if not url or not titulo:
                        continue

                    fragmento_elemento = (
                        bloque.select_one(
                            ".result__snippet"
                        )
                    )

                    fragmento = (
                        fragmento_elemento.get_text(
                            " ", strip=True
                        )
                        if fragmento_elemento
                        else ""
                    )

                    encontrados.append({
                        "titulo": titulo,
                        "url": url,
                        "fragmento": fragmento,
                        "oficial": _es_oficial(url),
                    })

            else:
                # Estructura habitual de resultados de Bing.
                for bloque in soup.select("li.b_algo"):
                    enlace = bloque.select_one("h2 a")

                    if enlace is None:
                        continue

                    url = _normalizar_url(
                        enlace.get("href", "")
                    )
                    titulo = enlace.get_text(
                        " ", strip=True
                    )

                    if not url or not titulo:
                        continue

                    fragmento_elemento = bloque.select_one(
                        ".b_caption p, p"
                    )

                    fragmento = (
                        fragmento_elemento.get_text(
                            " ", strip=True
                        )
                        if fragmento_elemento
                        else ""
                    )

                    encontrados.append({
                        "titulo": titulo,
                        "url": url,
                        "fragmento": fragmento,
                        "oficial": _es_oficial(url),
                    })

            # Solo termina cuando realmente hay resultados.
            if encontrados:
                resultados.extend(encontrados)

                # Evita repetir los mismos resultados
                # en el segundo buscador.
                break

            errores.append(
                f"{buscador['nombre']} respondió, "
                "pero no se pudieron interpretar sus resultados."
            )

        except requests.RequestException as error:
            errores.append(
                f"{buscador['nombre']}: "
                f"{type(error).__name__}: {error}"
            )

        except Exception as error:
            errores.append(
                f"{buscador['nombre']}: "
                f"error al procesar resultados: {error}"
            )

    # Quitar enlaces repetidos.
    unicos = {}

    for resultado in resultados:
        url = resultado["url"]

        if url and url not in unicos:
            unicos[url] = resultado

    resultados = list(unicos.values())

    resultados.sort(
        key=lambda item: (
            not item["oficial"],
            not bool(item["fragmento"]),
        )
    )

    if not resultados:
        raise RuntimeError(
            "Ningún buscador devolvió resultados interpretables. "
            + " | ".join(errores)
        )

    return resultados[:limite]



def buscar_norma(consulta, tipo="Todas", limite=MAX_RESULTADOS):
    """
    Busca una disposición colombiana por nombre o número.

    Retorna un diccionario con:
      - consulta
      - resultados
      - errores
    """
    consulta = (consulta or "").strip()

    if len(consulta) < 3:
        raise ValueError(
            "Escribe al menos 3 caracteres para buscar la norma."
        )

    tipos_validos = (
        "Todas",
        "Ley",
        "Decreto",
        "Resolución",
        "Circular",
        "Otro",
    )

    if tipo not in tipos_validos:
        tipo = "Todas"

    limite = max(1, min(int(limite), MAX_RESULTADOS))

    termino = consulta
    if tipo != "Todas" and tipo != "Otro":
        if tipo.lower() not in consulta.lower():
            termino = f"{tipo} {consulta}"

    consultas = [
    f'{termino} Colombia norma',
    f'{termino} site:suin-juriscol.gov.co',
    f'{termino} site:funcionpublica.gov.co',
    ]

    resultados = []
    errores = []

    
    for busqueda in consultas:
        try:
            encontrados = _buscar_duckduckgo(
                busqueda,
                limite=limite,
            )
            resultados.extend(encontrados)

        except Exception as error:
            errores.append(str(error))

        # No repetir búsquedas si ya hay suficientes resultados.
        if len(resultados) >= limite:
            break


    # Elimina enlaces repetidos.
    unicos = {}
    for resultado in resultados:
        url = resultado["url"]
        if url and url not in unicos:
            unicos[url] = resultado

    resultados = list(unicos.values())

    # Prioriza los dominios oficiales sin descartar otras fuentes.
    resultados.sort(
        key=lambda item: (
            not item["oficial"],
            not bool(item["fragmento"]),
            item["titulo"].lower(),
        )
    )

    return {
        "consulta": consulta,
        "resultados": resultados[:limite],
        "errores": list(dict.fromkeys(errores)),
    }


def extraer_previsualizacion(url):
    """
    Intenta obtener el título, la descripción y el texto de una página.
    Algunas páginas bloquean las consultas automáticas.
    """
    url = _normalizar_url(url)

    if not url:
        raise ValueError("El enlace no es válido.")

    respuesta = requests.get(
        url,
        headers=CABECERAS,
        timeout=TIMEOUT,
        allow_redirects=True,
    )
    respuesta.raise_for_status()

    tipo_contenido = respuesta.headers.get(
        "Content-Type", ""
    ).lower()

    if "text/html" not in tipo_contenido:
        return {
            "titulo": url,
            "descripcion": (
                "El enlace no es una página HTML. "
                "Ábrelo para consultar el documento original."
            ),
            "texto": "",
            "url": respuesta.url,
        }

    soup = BeautifulSoup(respuesta.text, "html.parser")

    titulo = (
        soup.title.get_text(" ", strip=True)
        if soup.title else url
    )

    meta = soup.find(
        "meta",
        attrs={"name": "description"},
    )

    descripcion = (
        meta.get("content", "").strip()
        if meta else ""
    )

    for elemento in soup.select(
        "script, style, nav, footer, header, "
        "noscript, iframe, svg, form"
    ):
        elemento.decompose()

    contenido = soup.find("main") or soup.find("article") or soup.body

    texto = (
        contenido.get_text(" ", strip=True)
        if contenido else ""
    )

    texto = " ".join(texto.split())

    return {
        "titulo": titulo,
        "descripcion": descripcion,
        "texto": texto[:MAX_CARACTERES_PREVIA],
        "url": respuesta.url,
    }

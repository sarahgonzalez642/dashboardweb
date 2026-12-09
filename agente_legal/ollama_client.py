import json

import requests

from agente_legal.config import (
    OLLAMA_URL,
    OLLAMA_MODEL,
    OLLAMA_TIMEOUT_CONEXION,
    OLLAMA_TIMEOUT_LECTURA,
    OLLAMA_NUM_CTX,
    OLLAMA_NUM_PREDICT,
    OLLAMA_KEEP_ALIVE,
)


NIVELES_VALIDOS = {"ALTA", "MEDIA", "BAJA", "NO_DETERMINADA"}


def verificar_ollama():
    """
    Comprueba que Ollama responde y que el modelo está descargado.
    Lanza RuntimeError con un mensaje claro si algo falla.
    """

    try:
        respuesta = requests.get(
            f"{OLLAMA_URL}/api/tags",
            timeout=OLLAMA_TIMEOUT_CONEXION
        )
        respuesta.raise_for_status()

    except Exception as error:
        raise RuntimeError(
            f"Ollama no está disponible en {OLLAMA_URL} ({error}). "
            "Inicia la aplicación de Ollama o ejecuta 'ollama serve'."
        )

    nombres = {
        modelo.get("name", "")
        for modelo in respuesta.json().get("models", [])
    }

    if (
        OLLAMA_MODEL not in nombres
        and f"{OLLAMA_MODEL}:latest" not in nombres
    ):
        raise RuntimeError(
            f"El modelo '{OLLAMA_MODEL}' no está descargado. "
            f"Ejecuta: ollama pull {OLLAMA_MODEL}"
        )

    return True


def _generar(prompt):
    """
    Llama a Ollama con streaming. Así el timeout de lectura aplica entre
    fragmentos y no al tiempo total de generación (que en CPU puede ser largo).
    """

    partes = []

    with requests.post(
        f"{OLLAMA_URL}/api/generate",
        json={
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "stream": True,
            "format": "json",
            "keep_alive": OLLAMA_KEEP_ALIVE,
            "options": {
                "temperature": 0.1,
                "num_ctx": OLLAMA_NUM_CTX,
                "num_predict": OLLAMA_NUM_PREDICT,
            },
        },
        stream=True,
        timeout=(OLLAMA_TIMEOUT_CONEXION, OLLAMA_TIMEOUT_LECTURA),
    ) as respuesta:

        respuesta.raise_for_status()

        for linea in respuesta.iter_lines():

            if not linea:
                continue

            fragmento = json.loads(linea.decode("utf-8"))

            if fragmento.get("error"):
                raise RuntimeError(f"Ollama: {fragmento['error']}")

            partes.append(fragmento.get("response", ""))

            if fragmento.get("done"):
                break

    return "".join(partes)


def _interpretar_json(contenido):

    try:
        return json.loads(contenido)

    except json.JSONDecodeError:

        inicio = contenido.find("{")
        final = contenido.rfind("}")

        if inicio >= 0 and final > inicio:
            try:
                return json.loads(contenido[inicio:final + 1])
            except json.JSONDecodeError:
                pass

    raise ValueError("El modelo no devolvió un JSON válido")


def analizar_lote(items, fuente, perfil_empresa, fecha_desde, fecha_hasta):
    """
    items: lista de dicts {"id": int, "titulo": str, "contexto": str}.
    fecha_desde / fecha_hasta: texto "YYYY-MM-DD" con el rango consultado.
    Devuelve {"hallazgos": [{"id": int, ...}]} solo con los ítems que
    el modelo considera posiblemente relacionados con la empresa.
    """

    listado = "\n".join(
        f"[{item['id']}] {item['titulo']}"
        + (
            f" || {item['contexto']}"
            if item.get("contexto")
            and item["contexto"] != item["titulo"]
            else ""
        )
        for item in items
    )

    prompt = f"""Eres un analista de vigilancia normativa para una empresa colombiana.
No inventes normas, números, fechas, artículos ni obligaciones.
Trabaja solo con el listado numerado de documentos publicado por la fuente.

FUENTE: {fuente}
RANGO DE FECHAS CONSULTADO: del {fecha_desde} al {fecha_hasta}

PERFIL DE LA EMPRESA:
{perfil_empresa}

LISTADO DE DOCUMENTOS (formato: [id] título || contexto):
{listado}

Instrucciones:
- Incluye únicamente los documentos que posiblemente se relacionen con el perfil de la empresa.
- Si un documento indica con claridad una fecha fuera del rango consultado, NO lo incluyas.
- Si un documento no tiene relación clara, NO lo incluyas.
- Usa el mismo id del listado. No agregues ids que no existan.
- Si un dato no aparece en el listado, usa una cadena vacía.
- "obligaciones" y "acciones_sugeridas" solo si el texto del listado lo permite; si no, cadena vacía.
- No afirmes que la norma aplica de forma definitiva; indica una posible aplicabilidad.
- nivel_aplicabilidad debe ser uno de: ALTA, MEDIA, BAJA, NO_DETERMINADA.

Responde EXCLUSIVAMENTE con JSON válido con esta estructura:

{{"hallazgos": [{{"id": 0, "tipo_norma": "", "numero_norma": "", "fecha_norma": "", "descripcion": "", "aplicabilidad": "", "nivel_aplicabilidad": "", "obligaciones": "", "acciones_sugeridas": ""}}]}}

Si ninguno es relevante responde: {{"hallazgos": []}}
"""

    contenido = _generar(prompt)

    resultado = _interpretar_json(contenido)

    if not isinstance(resultado, dict) or not isinstance(
        resultado.get("hallazgos", []), list
    ):
        raise ValueError("Estructura JSON inesperada del modelo")

    return resultado
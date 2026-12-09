import calendar
import re
from datetime import date, datetime, timedelta

from agente_legal.fuentes_oficiales import fuentes_por_entidades

from agente_legal.config import (
    PALABRAS_CLAVE,
    DIAS_REVISION,
    LOTE_ENLACES,
    MAX_ENLACES_POR_FUENTE,
    FILTRAR_POR_FECHA,
    MAX_ERRORES_SEGUIDOS_OLLAMA,
)

from agente_legal.crawler import (
    extraer_contenido,
    fuera_de_rango,
    puntaje_palabras_clave,
)

from agente_legal.ollama_client import (
    analizar_lote,
    verificar_ollama,
    NIVELES_VALIDOS,
)

from database.normograma_db import (
    guardar_hallazgo,
    registrar_ejecucion,
)


CAMPOS_TEXTO = (
    "tipo_norma",
    "numero_norma",
    "fecha_norma",
    "descripcion",
    "aplicabilidad",
    "obligaciones",
    "acciones_sugeridas",
)


# ---------------------------------------------------------------------------
# RANGO DE FECHAS
# ---------------------------------------------------------------------------

def parsear_limite(texto, es_fin=False):
    """
    Convierte texto en un datetime.date. Acepta:
        "2024"        -> 2024-01-01 (inicio)  /  2024-12-31 (fin)
        "2024-03"     -> 2024-03-01 (inicio)  /  2024-03-31 (fin)
        "2024-03-15"  -> 2024-03-15
    """

    texto = str(texto or "").strip()

    partes = re.fullmatch(r"(\d{4})(?:-(\d{1,2}))?(?:-(\d{1,2}))?", texto)

    if not partes:
        raise ValueError(
            f"Fecha no válida: '{texto}'. Usa AAAA, AAAA-MM o AAAA-MM-DD."
        )

    anio = int(partes.group(1))
    mes = partes.group(2)
    dia = partes.group(3)

    if mes is None:
        return date(anio, 12, 31) if es_fin else date(anio, 1, 1)

    mes = int(mes)

    if not 1 <= mes <= 12:
        raise ValueError(f"Mes no válido en '{texto}'.")

    if dia is None:
        if es_fin:
            return date(anio, mes, calendar.monthrange(anio, mes)[1])
        return date(anio, mes, 1)

    return date(anio, mes, int(dia))


def resolver_rango(fecha_desde=None, fecha_hasta=None):
    """
    Devuelve (desde, hasta) como datetime.date.

    - Sin parámetros: los últimos DIAS_REVISION días hasta hoy.
    - Solo desde: desde esa fecha hasta hoy.
    - Solo hasta: desde 1900 hasta esa fecha (poco usual).
    Acepta date, datetime o texto (AAAA, AAAA-MM, AAAA-MM-DD).
    """

    hoy = datetime.now().date()

    def _convertir(valor, es_fin):
        if valor is None or valor == "":
            return None
        if isinstance(valor, datetime):
            return valor.date()
        if isinstance(valor, date):
            return valor
        return parsear_limite(valor, es_fin=es_fin)

    desde = _convertir(fecha_desde, es_fin=False)
    hasta = _convertir(fecha_hasta, es_fin=True)

    if desde is None and hasta is None:
        return hoy - timedelta(days=DIAS_REVISION), hoy

    if desde is None:
        desde = date(1900, 1, 1)

    if hasta is None:
        hasta = hoy

    if desde > hasta:
        raise ValueError(
            f"El rango no es válido: la fecha inicial ({desde}) "
            f"es posterior a la final ({hasta})."
        )

    return desde, hasta


# ---------------------------------------------------------------------------
# UTILIDADES
# ---------------------------------------------------------------------------

def construir_perfil_empresa():

    return (
        "Empresa colombiana que desarrolla actividades "
        "empresariales y de campo, con gestión de seguridad "
        "y salud en el trabajo, gestión ambiental, contratistas "
        "y actividades relacionadas con el sector de hidrocarburos. "
        "Las palabras clave prioritarias son: "
        + ", ".join(PALABRAS_CLAVE)
    )


def _texto(valor):
    return "" if valor is None else str(valor).strip()


def _dividir(lista, tamano):
    for i in range(0, len(lista), tamano):
        yield lista[i:i + tamano]


def _seleccionar_candidatos(enlaces, desde, hasta, maximo):
    """Filtra por rango de fechas y palabras clave ANTES de usar el modelo."""

    candidatos = []

    for enlace in enlaces:

        if FILTRAR_POR_FECHA and fuera_de_rango(enlace, desde, hasta):
            continue

        puntaje = puntaje_palabras_clave(enlace, PALABRAS_CLAVE)

        if puntaje <= 0:
            continue

        candidatos.append((puntaje, enlace))

    # Más coincidencias primero; a igual puntaje se conserva el orden de la página.
    candidatos.sort(key=lambda x: -x[0])

    return [e for _, e in candidatos][:maximo]


def _construir_hallazgo(crudo, enlace, fuente):
    """
    Título y URL salen del enlace real de la página (no del modelo), y se
    garantiza que estén todas las claves que exige la inserción en BD.
    """

    hallazgo = {campo: _texto(crudo.get(campo)) for campo in CAMPOS_TEXTO}

    nivel = _texto(crudo.get("nivel_aplicabilidad")).upper().replace(" ", "_")

    hallazgo["nivel_aplicabilidad"] = (
        nivel if nivel in NIVELES_VALIDOS else "NO_DETERMINADA"
    )

    hallazgo["titulo"] = enlace["titulo"]
    hallazgo["fuente_url"] = enlace["url"]
    hallazgo["fuente_nombre"] = fuente["nombre"]
    hallazgo["entidad"] = fuente.get("entidad", "")

    return hallazgo


# ---------------------------------------------------------------------------
# EJECUCIÓN
# ---------------------------------------------------------------------------

def ejecutar_vigilancia(
    fecha_desde=None,
    fecha_hasta=None,
    max_enlaces_por_fuente=None,
    entidades=None,
):
    """
    fecha_desde / fecha_hasta: date o texto (AAAA, AAAA-MM, AAAA-MM-DD).
        Si no se envían, se usan los últimos DIAS_REVISION días.
    max_enlaces_por_fuente: tope de documentos a analizar por fuente
        (si es None se usa MAX_ENLACES_POR_FUENTE de config.py).
    entidades: lista con los nombres de las entidades públicas a consultar
        (los de ENTIDADES_PUBLICAS). Si es None o vacía, se consultan todas.
    """

    desde, hasta = resolver_rango(fecha_desde, fecha_hasta)

    desde_txt = desde.strftime("%Y-%m-%d")
    hasta_txt = hasta.strftime("%Y-%m-%d")

    maximo = int(max_enlaces_por_fuente or MAX_ENLACES_POR_FUENTE)

    entidades = list(entidades or [])

    fuentes, entidades_sin_fuente = fuentes_por_entidades(entidades)

    if not fuentes:
        raise ValueError(
            "Ninguna de las entidades seleccionadas tiene una página de "
            "consulta configurada. Agrega su URL en "
            "agente_legal/fuentes_oficiales.py o elige otras entidades."
        )

    print(f"[AGENTE] Rango de consulta: {desde_txt} a {hasta_txt}")

    if entidades:
        print(
            f"[AGENTE] Entidades seleccionadas: {len(entidades)} "
            f"({len(fuentes)} fuentes a consultar)"
        )
    else:
        print(
            f"[AGENTE] Sin filtro de entidades: "
            f"{len(fuentes)} fuentes a consultar"
        )

    for entidad in entidades_sin_fuente:
        print(f"[AGENTE][AVISO] Sin página de consulta configurada: {entidad}")

    verificar_ollama()

    perfil = construir_perfil_empresa()

    fuentes_consultadas = 0
    documentos_encontrados = 0
    hallazgos_nuevos = 0

    errores = []

    for fuente in fuentes:

        print(f"[AGENTE] Consultando: {fuente['nombre']}")

        # 1) Descarga y extracción
        try:
            contenido = extraer_contenido(fuente["url"])

        except Exception as error:
            mensaje = f"{fuente['nombre']}: {error}"
            errores.append(mensaje)
            print("[AGENTE][ERROR]", mensaje)
            continue

        fuentes_consultadas += 1

        enlaces = contenido.get("enlaces", [])
        documentos_encontrados += len(enlaces)

        if not enlaces:
            print(
                "[AGENTE][INFO] Sin enlaces normativos detectados "
                "(la página puede cargarse con JavaScript)."
            )
            continue

        # 2) Filtro local (rango de fechas + palabras clave)
        candidatos = _seleccionar_candidatos(enlaces, desde, hasta, maximo)

        print(
            f"[AGENTE][INFO] {len(enlaces)} documentos, "
            f"{len(candidatos)} por analizar."
        )

        if not candidatos:
            continue

        # 3) Análisis con Ollama por lotes
        for indice, enlace in enumerate(candidatos):
            enlace["id"] = indice

        lotes = list(_dividir(candidatos, LOTE_ENLACES))
        errores_seguidos = 0
        errores_fuente = []

        for numero_lote, lote in enumerate(lotes, start=1):

            try:
                resultado = analizar_lote(
                    items=lote,
                    fuente=fuente["nombre"],
                    perfil_empresa=perfil,
                    fecha_desde=desde_txt,
                    fecha_hasta=hasta_txt,
                )

            except Exception as error:
                errores_seguidos += 1
                errores_fuente.append(
                    f"lote {numero_lote}/{len(lotes)}: {error}"
                )
                print(
                    f"[AGENTE][ERROR] {fuente['nombre']} "
                    f"(lote {numero_lote}/{len(lotes)}): {error}"
                )

                if errores_seguidos >= MAX_ERRORES_SEGUIDOS_OLLAMA:
                    print("[AGENTE][ERROR] Se abandona esta fuente.")
                    break

                continue

            errores_seguidos = 0

            for crudo in resultado.get("hallazgos", []):

                try:
                    posicion = int(crudo.get("id"))
                except (TypeError, ValueError):
                    continue

                if not 0 <= posicion < len(candidatos):
                    continue

                hallazgo = _construir_hallazgo(
                    crudo,
                    candidatos[posicion],
                    fuente
                )

                if guardar_hallazgo(hallazgo):
                    hallazgos_nuevos += 1

        if errores_fuente:
            errores.append(
                f"{fuente['nombre']}: {errores_fuente[0]}"
                + (
                    f" (+{len(errores_fuente) - 1} errores más)"
                    if len(errores_fuente) > 1
                    else ""
                )
            )

    if fuentes_consultadas == 0:
        estado = "ERROR"
    elif errores:
        estado = "OK_CON_ERRORES"
    else:
        estado = "OK"

    cabecera_detalle = [f"Rango consultado: {desde_txt} a {hasta_txt}"]

    if entidades:
        cabecera_detalle.append(
            "Entidades: " + "; ".join(entidades)
        )

    if entidades_sin_fuente:
        cabecera_detalle.append(
            "Sin fuente configurada: " + "; ".join(entidades_sin_fuente)
        )

    detalle = "\n".join(cabecera_detalle + errores)

    registrar_ejecucion(
        fuentes_consultadas=fuentes_consultadas,
        documentos_encontrados=documentos_encontrados,
        hallazgos_nuevos=hallazgos_nuevos,
        estado=estado,
        detalle=detalle
    )

    return {
        "fuentes_consultadas": fuentes_consultadas,
        "documentos_encontrados": documentos_encontrados,
        "hallazgos_nuevos": hallazgos_nuevos,
        "errores": errores,
        "fecha_desde": desde_txt,
        "fecha_hasta": hasta_txt,
        "entidades_seleccionadas": entidades,
        "entidades_sin_fuente": entidades_sin_fuente,
    }
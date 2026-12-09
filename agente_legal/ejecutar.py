import argparse
import os
import sys
import traceback


# Permite ejecutar este archivo directamente desde
# el Programador de tareas de Windows.

BASE_DIR = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)


# Evita errores de codificación (tildes) al ejecutar desde el
# Programador de tareas o redirigir la salida a un archivo.
for flujo in (sys.stdout, sys.stderr):
    try:
        flujo.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


from agente_legal.agent import ejecutar_vigilancia
from agente_legal.fuentes_oficiales import ENTIDADES_PUBLICAS, tiene_fuente


def _leer_argumentos():

    parser = argparse.ArgumentParser(
        description="Agente de vigilancia normativa J&M"
    )

    parser.add_argument(
        "--desde",
        default=None,
        help="Fecha inicial: AAAA, AAAA-MM o AAAA-MM-DD "
             "(por defecto: últimos días configurados en config.py)",
    )

    parser.add_argument(
        "--hasta",
        default=None,
        help="Fecha final: AAAA, AAAA-MM o AAAA-MM-DD (por defecto: hoy)",
    )

    parser.add_argument(
        "--max-enlaces",
        type=int,
        default=None,
        help="Máximo de documentos a analizar por fuente",
    )

    parser.add_argument(
        "--entidades",
        default=None,
        help="Entidades a consultar, separadas por punto y coma. "
             "Ejemplo: --entidades \"Ministerio del Trabajo;"
             "Agencia Nacional de Hidrocarburos\" "
             "(por defecto: todas)",
    )

    parser.add_argument(
        "--listar-entidades",
        action="store_true",
        help="Muestra las entidades disponibles y termina",
    )

    return parser.parse_args()


if __name__ == "__main__":

    argumentos = _leer_argumentos()

    if argumentos.listar_entidades:

        for entidad in ENTIDADES_PUBLICAS:
            marca = "OK " if tiene_fuente(entidad) else "-- "
            print(marca + entidad)

        print("\nOK = tiene página de consulta, -- = sin fuente configurada")
        sys.exit(0)

    entidades = [
        e.strip()
        for e in (argumentos.entidades or "").split(";")
        if e.strip()
    ]

    print("=" * 70)
    print("AGENTE DE VIGILANCIA NORMATIVA J&M")
    print("=" * 70)

    try:

        resultado = ejecutar_vigilancia(
            fecha_desde=argumentos.desde,
            fecha_hasta=argumentos.hasta,
            max_enlaces_por_fuente=argumentos.max_enlaces,
            entidades=entidades,
        )

        print()
        print(
            "Rango consultado:",
            resultado["fecha_desde"], "a", resultado["fecha_hasta"]
        )
        print("Fuentes consultadas:", resultado["fuentes_consultadas"])
        print("Documentos encontrados:", resultado["documentos_encontrados"])
        print("Hallazgos nuevos:", resultado["hallazgos_nuevos"])

        if resultado["errores"]:

            print("\nERRORES:")

            for error in resultado["errores"]:
                print("-", error)

        if resultado["fuentes_consultadas"] == 0:
            sys.exit(2)

    except ValueError as error:

        print("ERROR EN LOS PARÁMETROS:", error)
        sys.exit(3)

    except Exception as error:

        print("ERROR FATAL:", error)

        traceback.print_exc()

        sys.exit(1)

import io

from datetime import datetime
from xml.sax.saxutils import escape

import pandas as pd

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm

from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    LongTable,
    TableStyle,
    PageBreak
)

from database.plan_anual_db import (
    obtener_hojas_plan,
    cargar_hoja_plan
)


# ============================================================
# LIMPIAR DATAFRAME
# ============================================================

def _limpiar_dataframe(df):

    if df is None:
        return pd.DataFrame()

    return df.fillna("")


# ============================================================
# EXPORTAR EXCEL
# ============================================================

def generar_excel_plan_anual(
    nombre_hoja=None,
    anio=2026
):

    buffer = io.BytesIO()

    libro = Workbook()

    libro.remove(
        libro.active
    )

    hojas = (
        [nombre_hoja]
        if nombre_hoja
        else obtener_hojas_plan(anio=anio)
    )

    for nombre in hojas:

        df = _limpiar_dataframe(
            cargar_hoja_plan(
                nombre,
                anio=anio
            )
        )

        ws = libro.create_sheet(
            title=nombre[:31]
        )

        ws.append(
            ["FILA EXCEL"] + list(df.columns[1:])
        )

        for _, fila in df.iterrows():

            ws.append(
                [fila.get("Fila Excel")] +
                [
                    fila.get(c, "")
                    for c in df.columns[1:]
                ]
            )

        # Encabezados

        for celda in ws[1]:

            celda.font = Font(
                bold=True,
                color="000000"
            )

            celda.fill = PatternFill(
                "solid",
                fgColor="FFC107"
            )

            celda.alignment = Alignment(
                horizontal="center",
                vertical="center",
                wrap_text=True
            )

        # Ancho de columnas

        for columna in ws.columns:

            letra = get_column_letter(
                columna[0].column
            )

            ancho = max(
                len(str(c.value or ""))
                for c in columna
            )

            ws.column_dimensions[letra].width = min(
                max(ancho + 3, 12),
                40
            )

        ws.freeze_panes = "A2"

        ws.auto_filter.ref = ws.dimensions

    if not libro.sheetnames:

        libro.create_sheet(
            "Sin datos"
        )

    libro.save(buffer)

    buffer.seek(0)

    return buffer.getvalue()


# ============================================================
# EXPORTAR PDF
# ============================================================

def generar_pdf_plan_anual(
    nombre_hoja,
    anio=2026
):

    buffer = io.BytesIO()

    doc = SimpleDocTemplate(

        buffer,

        pagesize=landscape(A4),

        rightMargin=0.8 * cm,

        leftMargin=0.8 * cm,

        topMargin=1 * cm,

        bottomMargin=1 * cm
    )

    df = _limpiar_dataframe(
        cargar_hoja_plan(
            nombre_hoja,
            anio=anio
        )
    )

    elementos = []

    estilo_titulo = ParagraphStyle(
        "TituloPlan",
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=16,
        textColor=colors.HexColor("#121212"),
        spaceAfter=8
    )

    estilo_celda = ParagraphStyle(
        "CeldaPlan",
        fontName="Helvetica",
        fontSize=6,
        leading=7,
        wordWrap="CJK"
    )

    estilo_encabezado = ParagraphStyle(
        "EncabezadoPlan",
        fontName="Helvetica-Bold",
        fontSize=6,
        leading=7,
        textColor=colors.black,
        wordWrap="CJK"
    )

    # Encabezado corporativo

    elementos.append(
        Paragraph(
            "INGENIERÍA Y SUMINISTROS J&amp;M S.A.S.",
            estilo_titulo
        )
    )

    elementos.append(
        Paragraph(
            f"PLAN ANUAL DE TRABAJO {anio} - "
            f"{escape(nombre_hoja)}",
            estilo_titulo
        )
    )

    elementos.append(
        Paragraph(
            f"Fecha de generación: "
            f"{datetime.now().strftime('%d/%m/%Y %H:%M')}",
            estilo_celda
        )
    )

    elementos.append(
        Spacer(1, 10)
    )

    if df.empty:

        elementos.append(
            Paragraph(
                "No hay registros disponibles.",
                estilo_celda
            )
        )

    else:

        columnas = list(df.columns)

        # Dividir horizontalmente las columnas.

        bloques = [
            columnas[i:i + 6]
            for i in range(0, len(columnas), 6)
        ]

        for indice, bloque in enumerate(bloques):

            if indice > 0:

                elementos.append(
                    PageBreak()
                )

                elementos.append(
                    Paragraph(
                        f"{nombre_hoja} - Continuación",
                        estilo_titulo
                    )
                )

            datos = [[

                Paragraph(
                    escape(str(columna)),
                    estilo_encabezado
                )

                for columna in bloque

            ]]

            for _, fila in df.iterrows():

                datos.append([

                    Paragraph(
                        escape(str(fila[columna]))[:1500],
                        estilo_celda
                    )

                    for columna in bloque

                ])

            tabla = LongTable(

                datos,

                colWidths=[

                    (
                        landscape(A4)[0] - 1.6 * cm
                    ) / len(bloque)

                    for _ in bloque

                ],

                repeatRows=1,

                splitByRow=1
            )

            tabla.setStyle(
                TableStyle([

                    (
                        "BACKGROUND",
                        (0, 0),
                        (-1, 0),
                        colors.HexColor("#FFC107")
                    ),

                    (
                        "GRID",
                        (0, 0),
                        (-1, -1),
                        0.35,
                        colors.HexColor("#AAAAAA")
                    ),

                    (
                        "VALIGN",
                        (0, 0),
                        (-1, -1),
                        "TOP"
                    ),

                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [
                            colors.white,
                            colors.HexColor("#F2F2F2")
                        ]
                    ),

                    (
                        "LEFTPADDING",
                        (0, 0),
                        (-1, -1),
                        3
                    ),

                    (
                        "RIGHTPADDING",
                        (0, 0),
                        (-1, -1),
                        3
                    )

                ])
            )

            elementos.append(
                tabla
            )

    doc.build(elementos)

    buffer.seek(0)

    return buffer.getvalue()

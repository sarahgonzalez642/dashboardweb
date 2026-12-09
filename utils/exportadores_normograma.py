import io
from io import BytesIO

import pandas as pd

from openpyxl.styles import (
    Font,
    Alignment,
    PatternFill,
    Border,
    Side,
)

from openpyxl.utils import get_column_letter

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import (
    getSampleStyleSheet,
    ParagraphStyle,
)
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
)


# ============================================================
# EXPORTAR A EXCEL
# ============================================================

def generar_excel_normograma(df: pd.DataFrame) -> bytes:
    """
    Genera el archivo Excel del normograma.
    """

    output = BytesIO()

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:

        # ----------------------------------------------------
        # ESCRIBIR DATOS
        # ----------------------------------------------------

        df.to_excel(
            writer,
            sheet_name="Normograma",
            index=False,
            startrow=2
        )

        wb = writer.book
        ws = wb["Normograma"]

        # ----------------------------------------------------
        # TÍTULO
        # ----------------------------------------------------

        ultima_columna = max(
            1,
            len(df.columns)
        )

        ws.merge_cells(
            start_row=1,
            start_column=1,
            end_row=1,
            end_column=ultima_columna
        )

        titulo = ws.cell(
            row=1,
            column=1
        )

        titulo.value = "MATRIZ LEGAL / NORMOGRAMA"

        titulo.font = Font(
            bold=True,
            size=16
        )

        titulo.alignment = Alignment(
            horizontal="center",
            vertical="center"
        )

        ws.row_dimensions[1].height = 30

        # ----------------------------------------------------
        # ESTILO DE ENCABEZADOS
        # ----------------------------------------------------

        encabezado_fill = PatternFill(
            fill_type="solid",
            fgColor="1F4E78"
        )

        encabezado_font = Font(
            bold=True,
            color="FFFFFF"
        )

        borde = Border(
            left=Side(style="thin"),
            right=Side(style="thin"),
            top=Side(style="thin"),
            bottom=Side(style="thin")
        )

        for cell in ws[3]:

            cell.fill = encabezado_fill

            cell.font = encabezado_font

            cell.alignment = Alignment(
                horizontal="center",
                vertical="center",
                wrap_text=True
            )

            cell.border = borde

        ws.row_dimensions[3].height = 40

        # ----------------------------------------------------
        # ESTILO DE DATOS
        # ----------------------------------------------------

        for row in ws.iter_rows(
            min_row=4,
            max_row=ws.max_row,
            min_col=1,
            max_col=ultima_columna
        ):

            for cell in row:

                cell.alignment = Alignment(
                    vertical="top",
                    wrap_text=True
                )

                cell.border = borde

        # ----------------------------------------------------
        # ANCHO DE COLUMNAS
        # ----------------------------------------------------

        for columna in range(
            1,
            ultima_columna + 1
        ):

            letra = get_column_letter(
                columna
            )

            max_length = 0

            for cell in ws[letra]:

                try:

                    valor = (
                        str(cell.value)
                        if cell.value is not None
                        else ""
                    )

                    if len(valor) > max_length:
                        max_length = len(valor)

                except Exception:
                    pass

            ancho = min(
                max(max_length + 2, 12),
                45
            )

            ws.column_dimensions[
                letra
            ].width = ancho

        # ----------------------------------------------------
        # CONGELAR ENCABEZADOS
        # ----------------------------------------------------

        ws.freeze_panes = "A4"

        # ----------------------------------------------------
        # FILTRO
        # ----------------------------------------------------

        if ws.max_row >= 3:

            ultima_columna_letra = get_column_letter(
                ultima_columna
            )

            ws.auto_filter.ref = (
                f"A3:{ultima_columna_letra}{ws.max_row}"
            )

        # ----------------------------------------------------
        # CONFIGURACIÓN DE IMPRESIÓN
        # ----------------------------------------------------

        ws.sheet_properties.pageSetUpPr.fitToPage = True

        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0

        ws.page_setup.orientation = "landscape"

        ws.page_margins.left = 0.25
        ws.page_margins.right = 0.25
        ws.page_margins.top = 0.5
        ws.page_margins.bottom = 0.5

        ws.print_title_rows = "1:3"

    output.seek(0)

    return output.getvalue()


# ============================================================
# EXPORTAR A PDF
# ============================================================

def generar_pdf_normograma(df: pd.DataFrame) -> bytes:
    """
    Genera un PDF del normograma.

    La información se presenta como fichas verticales
    para evitar problemas de ReportLab cuando existen
    muchas columnas y textos extensos.
    """

    # --------------------------------------------------------
    # BUFFER
    # --------------------------------------------------------

    output = BytesIO()

    # --------------------------------------------------------
    # CONFIGURACIÓN DEL DOCUMENTO
    # --------------------------------------------------------

    documento = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=12 * mm,
        leftMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title="Matriz Legal / Normograma",
        author="Dashboard",
    )

    # --------------------------------------------------------
    # ESTILOS
    # --------------------------------------------------------

    estilos = getSampleStyleSheet()

    estilo_titulo = ParagraphStyle(
        "TituloNormograma",
        parent=estilos["Title"],
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=19,
        alignment=TA_CENTER,
        spaceAfter=6 * mm,
    )

    estilo_subtitulo = ParagraphStyle(
        "SubtituloNormograma",
        parent=estilos["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=10,
        alignment=TA_CENTER,
        spaceAfter=5 * mm,
    )

    estilo_registro = ParagraphStyle(
        "RegistroNormograma",
        parent=estilos["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=12,
        spaceBefore=4 * mm,
        spaceAfter=3 * mm,
    )

    estilo_campo = ParagraphStyle(
        "CampoNormograma",
        parent=estilos["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7,
        leading=8.5,
    )

    estilo_valor = ParagraphStyle(
        "ValorNormograma",
        parent=estilos["Normal"],
        fontName="Helvetica",
        fontSize=7,
        leading=8.5,
        wordWrap="CJK",
        splitLongWords=True,
    )

    # --------------------------------------------------------
    # LIMPIAR DATAFRAME
    # --------------------------------------------------------

    df_pdf = df.copy()

    df_pdf = df_pdf.fillna("")

    # --------------------------------------------------------
    # ELEMENTOS DEL DOCUMENTO
    # --------------------------------------------------------

    elementos = []

    elementos.append(
        Paragraph(
            "MATRIZ LEGAL / NORMOGRAMA",
            estilo_titulo
        )
    )

    elementos.append(
        Paragraph(
            f"Total de registros: {len(df_pdf)}",
            estilo_subtitulo
        )
    )

    # ========================================================
    # FUNCIÓN PARA LIMPIAR TEXTO
    # ========================================================

    def limpiar_texto(valor):

        if valor is None:
            return ""

        texto = str(valor)

        texto = texto.replace(
            "\r\n",
            "\n"
        )

        texto = texto.replace(
            "\r",
            "\n"
        )

        # Evitar cadenas sin espacios extremadamente largas
        palabras = []

        for palabra in texto.split(" "):

            if len(palabra) > 40:

                partes = [
                    palabra[i:i + 40]
                    for i in range(
                        0,
                        len(palabra),
                        40
                    )
                ]

                palabras.append(
                    " ".join(partes)
                )

            else:

                palabras.append(
                    palabra
                )

        texto = " ".join(
            palabras
        )

        return texto

    # ========================================================
    # GENERAR FICHAS
    # ========================================================

    for numero_registro, (_, fila) in enumerate(
        df_pdf.iterrows(),
        start=1
    ):

        # ----------------------------------------------------
        # TÍTULO DEL REGISTRO
        # ----------------------------------------------------

        elementos.append(
            Paragraph(
                f"REGISTRO {numero_registro}",
                estilo_registro
            )
        )

        # ----------------------------------------------------
        # DATOS DEL REGISTRO
        # ----------------------------------------------------

        datos_registro = []

        for columna, valor in fila.items():

            texto = limpiar_texto(
                valor
            )

            # Convertir saltos de línea a HTML
            texto = texto.replace(
                "\n",
                "<br/>"
            )

            campo = Paragraph(
                str(columna),
                estilo_campo
            )

            contenido = Paragraph(
                texto,
                estilo_valor
            )

            datos_registro.append(
                [
                    campo,
                    contenido
                ]
            )

        # ----------------------------------------------------
        # TABLA DEL REGISTRO
        # ----------------------------------------------------

        tabla = Table(
            datos_registro,
            colWidths=[
                48 * mm,
                128 * mm
            ],
            repeatRows=0,
            splitByRow=1,
            hAlign="LEFT",
        )

        tabla.setStyle(
            TableStyle(
                [
                    # Bordes
                    (
                        "GRID",
                        (0, 0),
                        (-1, -1),
                        0.4,
                        colors.grey
                    ),

                    # Fondo de los nombres de los campos
                    (
                        "BACKGROUND",
                        (0, 0),
                        (0, -1),
                        colors.HexColor(
                            "#EAF0F6"
                        )
                    ),

                    # Alineación vertical
                    (
                        "VALIGN",
                        (0, 0),
                        (-1, -1),
                        "TOP"
                    ),

                    # Espaciado
                    (
                        "LEFTPADDING",
                        (0, 0),
                        (-1, -1),
                        4
                    ),

                    (
                        "RIGHTPADDING",
                        (0, 0),
                        (-1, -1),
                        4
                    ),

                    (
                        "TOPPADDING",
                        (0, 0),
                        (-1, -1),
                        3
                    ),

                    (
                        "BOTTOMPADDING",
                        (0, 0),
                        (-1, -1),
                        3
                    ),
                ]
            )
        )

        elementos.append(
            tabla
        )

        elementos.append(
            Spacer(
                1,
                6 * mm
            )
        )

    # --------------------------------------------------------
    # GENERAR PDF
    # --------------------------------------------------------

    documento.build(
        elementos
    )

    output.seek(0)

    return output.getvalue()
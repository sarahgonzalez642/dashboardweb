"""Genera un documento Word (.docx) con códigos QR a partir de una plantilla.

Plantillas admitidas
--------------------
1. Plantilla corporativa  -> plantillas/Politicas_Institucionales.docx (por defecto)
2. Plantilla personalizada guardada -> plantillas/plantilla_personalizada.docx
3. Plantilla adjuntada en el momento (bytes de un .docx)

Marcadores opcionales dentro de una plantilla propia:
    {{TITULO}}  -> se reemplaza por el título (en el encabezado o en el cuerpo)
    {{QR}}      -> aquí se inserta la cuadrícula de códigos QR (debe estar en un
                   párrafo del cuerpo, no dentro de una tabla)

Si la plantilla no trae {{QR}}, la cuadrícula se agrega al final del documento
conservando todo lo que ya tenga la plantilla.
"""
import io
import os

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor, Twips

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLANTILLA_DOCX = os.path.join(BASE_DIR, "plantillas", "Politicas_Institucionales.docx")
PLANTILLA_PERSONALIZADA = os.path.join(BASE_DIR, "plantillas", "plantilla_personalizada.docx")

MARCADOR_TITULO = "{{TITULO}}"
MARCADOR_QR = "{{QR}}"

COLOR_TEXTO = RGBColor(0x1F, 0x39, 0x55)   # azul de la plantilla
COLOR_BORDE = "D9E1EA"                     # gris azulado de la plantilla

MARGEN_DEFECTO = 720                       # twips (1 cm = 567 twips)
POR_FILA = 2                               # QR por fila (como en la plantilla)
EMU_POR_TWIP = 635


# ----------------------------------------------------------------------------
# Gestión de plantillas
# ----------------------------------------------------------------------------
def validar_plantilla(contenido):
    """Comprueba que los bytes sean un .docx válido. Lanza ValueError si no lo son."""
    try:
        doc = Document(io.BytesIO(contenido))
    except Exception as e:
        raise ValueError(
            "El archivo no es un documento Word (.docx) válido. "
            "Si es .doc o .dotx, ábrelo en Word y guárdalo como .docx."
        ) from e
    if not doc.sections:
        raise ValueError("La plantilla no tiene ninguna sección de página.")
    return doc


def plantilla_personalizada_existe():
    return os.path.exists(PLANTILLA_PERSONALIZADA)


def leer_plantilla_personalizada():
    with open(PLANTILLA_PERSONALIZADA, "rb") as f:
        return f.read()


def guardar_plantilla_personalizada(contenido):
    """Guarda la plantilla como predeterminada para próximas generaciones."""
    validar_plantilla(contenido)
    os.makedirs(os.path.dirname(PLANTILLA_PERSONALIZADA), exist_ok=True)
    with open(PLANTILLA_PERSONALIZADA, "wb") as f:
        f.write(contenido)


def eliminar_plantilla_personalizada():
    if plantilla_personalizada_existe():
        os.remove(PLANTILLA_PERSONALIZADA)


def crear_plantilla_base():
    """Plantilla corporativa vacía con los marcadores {{TITULO}} y {{QR}}.
    Sirve de punto de partida: se descarga, se edita en Word y se vuelve a adjuntar."""
    doc = Document(PLANTILLA_DOCX)
    _vaciar_cuerpo(doc)
    _poner_titulo_corporativo(doc, MARCADOR_TITULO)
    doc.add_paragraph(MARCADOR_QR)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ----------------------------------------------------------------------------
# Utilidades de formato
# ----------------------------------------------------------------------------
def _bordes_celda(celda, lados):
    """Dibuja el borde fino de la plantilla solo en los lados indicados."""
    tc_pr = celda._tc.get_or_add_tcPr()
    bordes = OxmlElement("w:tcBorders")
    for lado in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{lado}")
        if lado in lados:
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), "4")
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), COLOR_BORDE)
        else:
            el.set(qn("w:val"), "nil")
        bordes.append(el)
    tc_pr.append(bordes)


def _fijar_ancho(celda, twips):
    celda.width = Twips(twips)


def _vaciar_cuerpo(doc):
    """Quita el contenido de ejemplo de la plantilla corporativa (conserva la sección:
    encabezado y márgenes)."""
    cuerpo = doc.element.body
    for hijo in list(cuerpo):
        if hijo.tag != qn("w:sectPr"):
            cuerpo.remove(hijo)
    # Libera las imágenes del contenido de ejemplo para que el archivo no pese de más
    for r_id, rel in list(doc.part.rels.items()):
        if rel.reltype.endswith("/image"):
            doc.part.drop_rel(r_id)


def _poner_titulo_corporativo(doc, titulo):
    """Plantilla corporativa: deja el logo del encabezado y reemplaza el texto del título."""
    parrafo = doc.sections[0].header.paragraphs[0]
    runs = parrafo.runs                    # [logo, "     POLÍTICAS ", "CORPORATIVA", "S"]
    if len(runs) < 2:
        return
    runs[1].text = "     " + titulo
    for run in runs[2:]:
        run._r.getparent().remove(run._r)


# ----------------------------------------------------------------------------
# Marcadores
# ----------------------------------------------------------------------------
def _reemplazar_en_parrafo(parrafo, marcador, valor):
    """Reemplaza el marcador aunque Word lo haya partido en varios runs.
    Solo toca runs de texto, así que no se pierden logos ni imágenes."""
    textos = parrafo._p.xpath("./w:r/w:t")
    if not textos:
        return False
    completo = "".join(t.text or "" for t in textos)
    if marcador not in completo:
        return False
    textos[0].text = completo.replace(marcador, valor)
    textos[0].set(qn("xml:space"), "preserve")
    for t in textos[1:]:
        t.text = ""
    return True


def _parrafos_encabezado(doc):
    """Todos los párrafos de los encabezados propios (incluye los que están en tablas)."""
    vistos = set()
    for seccion in doc.sections:
        for cab in (seccion.header, seccion.first_page_header, seccion.even_page_header):
            if cab.is_linked_to_previous:
                continue
            parrafos = list(cab.paragraphs)
            for tabla in cab.tables:
                for fila in tabla.rows:
                    for celda in fila.cells:
                        parrafos.extend(celda.paragraphs)
            for p in parrafos:
                if id(p._p) not in vistos:
                    vistos.add(id(p._p))
                    yield p


def _aplicar_titulo(doc, titulo, es_corporativa):
    hecho = False
    for p in _parrafos_encabezado(doc):
        hecho = _reemplazar_en_parrafo(p, MARCADOR_TITULO, titulo) or hecho
    for p in doc.paragraphs:
        hecho = _reemplazar_en_parrafo(p, MARCADOR_TITULO, titulo) or hecho
    if not hecho and es_corporativa:
        _poner_titulo_corporativo(doc, titulo)


def _buscar_marcador_qr(doc):
    for p in doc.paragraphs:
        if MARCADOR_QR in p.text:
            return p
    return None


# ----------------------------------------------------------------------------
# Página
# ----------------------------------------------------------------------------
def _orientar(doc, orientacion):
    """orientacion: 'horizontal', 'vertical' o 'plantilla' (respeta la de la plantilla).
    Conserva el tamaño de papel de la plantilla. Devuelve (ancho_util_twips, es_horizontal)."""
    for seccion in doc.sections:
        ancho = int(seccion.page_width) // EMU_POR_TWIP
        alto = int(seccion.page_height) // EMU_POR_TWIP
        if orientacion == "horizontal":
            seccion.orientation = WD_ORIENT.LANDSCAPE
            seccion.page_width, seccion.page_height = Twips(max(ancho, alto)), Twips(min(ancho, alto))
        elif orientacion == "vertical":
            seccion.orientation = WD_ORIENT.PORTRAIT
            seccion.page_width, seccion.page_height = Twips(min(ancho, alto)), Twips(max(ancho, alto))

    ultima = doc.sections[-1]
    ancho = int(ultima.page_width) // EMU_POR_TWIP
    alto = int(ultima.page_height) // EMU_POR_TWIP
    izq = int(ultima.left_margin) // EMU_POR_TWIP if ultima.left_margin is not None else MARGEN_DEFECTO
    der = int(ultima.right_margin) // EMU_POR_TWIP if ultima.right_margin is not None else MARGEN_DEFECTO
    return ancho - izq - der, ancho > alto


# ----------------------------------------------------------------------------
# Generación
# ----------------------------------------------------------------------------
def generar_docx_qr(items, titulo, orientacion="horizontal", plantilla_bytes=None):
    """items: lista de (nombre, bytes_png).
    orientacion: 'horizontal', 'vertical' o 'plantilla'.
    plantilla_bytes: bytes de un .docx propio; si es None se usa la plantilla corporativa.
    Devuelve los bytes del .docx listo para descargar."""
    if not items:
        raise ValueError("No hay códigos QR seleccionados.")

    es_corporativa = plantilla_bytes is None
    if es_corporativa:
        if not os.path.exists(PLANTILLA_DOCX):
            raise FileNotFoundError(
                f"No se encontró la plantilla en {PLANTILLA_DOCX}. "
                "Copia Politicas_Institucionales.docx en la carpeta 'plantillas'."
            )
        doc = Document(PLANTILLA_DOCX)
    else:
        doc = validar_plantilla(plantilla_bytes)

    marcador_qr = None if es_corporativa else _buscar_marcador_qr(doc)
    if es_corporativa:
        _vaciar_cuerpo(doc)

    _aplicar_titulo(doc, titulo.strip() or "POLÍTICAS CORPORATIVAS", es_corporativa)
    ancho_util, es_horizontal = _orientar(doc, orientacion)

    # Cada QR ocupa 2 columnas: [imagen | nombre]
    ancho_par = ancho_util // POR_FILA
    ancho_img = 2200 if es_horizontal else 1800
    ancho_txt = max(ancho_par - ancho_img, 1200)
    lado_qr = Cm(2.6) if es_horizontal else Cm(2.3)
    anchos = [ancho_img, ancho_txt] * POR_FILA

    filas = (len(items) + POR_FILA - 1) // POR_FILA
    tabla = doc.add_table(rows=filas, cols=POR_FILA * 2)
    tabla.alignment = WD_TABLE_ALIGNMENT.CENTER
    tabla.autofit = False
    for i, ancho in enumerate(anchos):
        tabla.columns[i].width = Twips(ancho)

    for n, (nombre, png) in enumerate(items):
        fila, pos = divmod(n, POR_FILA)
        celda_img = tabla.cell(fila, pos * 2)
        celda_txt = tabla.cell(fila, pos * 2 + 1)

        _bordes_celda(celda_img, ("top", "left", "bottom"))
        _bordes_celda(celda_txt, ("top", "right", "bottom"))

        p_img = celda_img.paragraphs[0]
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.add_run().add_picture(io.BytesIO(png), width=lado_qr, height=lado_qr)

        p_txt = celda_txt.paragraphs[0]
        p_txt.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p_txt.add_run(str(nombre))
        run.bold = True
        run.font.size = Pt(11)
        run.font.color.rgb = COLOR_TEXTO

    # Anchos, alineación vertical y alto mínimo de todas las celdas
    for fila in tabla.rows:
        tr_pr = fila._tr.get_or_add_trPr()
        tr_pr.append(OxmlElement("w:cantSplit"))     # la fila no se parte entre páginas
        fila.height = Twips(1500)
        for c, celda in enumerate(fila.cells):
            _fijar_ancho(celda, anchos[c])
            celda.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER

    # Si el último QR queda solo en su fila, la mitad vacía no lleva borde
    resto = len(items) % POR_FILA
    if resto:
        for pos in range(resto, POR_FILA):
            for celda in (tabla.cell(filas - 1, pos * 2), tabla.cell(filas - 1, pos * 2 + 1)):
                _bordes_celda(celda, ())

    if marcador_qr is not None:
        # Coloca la tabla donde está {{QR}} y limpia el marcador
        marcador_qr._p.addprevious(tabla._tbl)
        _reemplazar_en_parrafo(marcador_qr, MARCADOR_QR, "")
        if not marcador_qr.text.strip() and not marcador_qr._p.xpath(".//w:drawing"):
            marcador_qr._p.getparent().remove(marcador_qr._p)
        # Word exige un párrafo después de una tabla; si quedó al final, agrega uno mínimo
        if tabla._tbl.getnext() is None or tabla._tbl.getnext().tag == qn("w:sectPr"):
            doc.add_paragraph().paragraph_format.space_after = Pt(0)
    else:
        # Word exige un párrafo final después de una tabla; lo dejamos mínimo
        doc.add_paragraph().paragraph_format.space_after = Pt(0)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
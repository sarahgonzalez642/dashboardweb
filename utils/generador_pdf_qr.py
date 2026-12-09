"""Convierte el documento de códigos QR a PDF.

Orden de intentos (se usa el primero que funcione):
  1. Microsoft Word (solo Windows, requiere Word instalado y `pip install docx2pdf`)
     -> PDF idéntico al .docx.
  2. LibreOffice en modo silencioso (si está instalado)
     -> PDF casi idéntico al .docx.
  3. reportlab (ya incluido en requirements.txt)
     -> PDF con diseño simplificado (logo, título y cuadrícula de QR). Siempre funciona.
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape


# ----------------------------------------------------------------------------
# 1. Microsoft Word
# ----------------------------------------------------------------------------
def _con_word(docx_bytes):
    if sys.platform != "win32":
        return None
    try:
        from docx2pdf import convert
    except ImportError:
        return None
    try:
        import pythoncom
    except ImportError:
        pythoncom = None

    with tempfile.TemporaryDirectory() as tmp:
        entrada = os.path.join(tmp, "documento.docx")
        salida = os.path.join(tmp, "documento.pdf")
        with open(entrada, "wb") as f:
            f.write(docx_bytes)
        if pythoncom:
            pythoncom.CoInitialize()          # necesario: Streamlit corre en otro hilo
        try:
            convert(entrada, salida)
        finally:
            if pythoncom:
                pythoncom.CoUninitialize()
        if os.path.exists(salida):
            with open(salida, "rb") as f:
                return f.read()
    return None


# ----------------------------------------------------------------------------
# 2. LibreOffice
# ----------------------------------------------------------------------------
def _buscar_libreoffice():
    for nombre in ("soffice", "soffice.exe", "libreoffice"):
        ruta = shutil.which(nombre)
        if ruta:
            return ruta
    for candidato in (
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
    ):
        if os.path.exists(candidato):
            return candidato
    return None


def _con_libreoffice(docx_bytes):
    exe = _buscar_libreoffice()
    if not exe:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        entrada = os.path.join(tmp, "documento.docx")
        with open(entrada, "wb") as f:
            f.write(docx_bytes)
        perfil = Path(tmp, "perfil").as_uri()   # perfil propio: evita bloqueos si LibreOffice está abierto
        comando = [exe, f"-env:UserInstallation={perfil}", "--headless",
                   "--convert-to", "pdf", "--outdir", tmp, entrada]
        extra = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
        subprocess.run(comando, capture_output=True, timeout=180, check=False, **extra)
        salida = os.path.join(tmp, "documento.pdf")
        if os.path.exists(salida):
            with open(salida, "rb") as f:
                return f.read()
    return None


# ----------------------------------------------------------------------------
# 3. reportlab (respaldo, siempre disponible)
# ----------------------------------------------------------------------------
def _pdf_reportlab(items, titulo, horizontal=True, logo_path=None):
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Table, TableStyle

    tamano = landscape(A4) if horizontal else A4
    margen = 1.27 * cm
    azul = colors.HexColor("#1F3955")
    borde = colors.HexColor("#D9E1EA")
    estilo = ParagraphStyle("nombre_qr", fontName="Helvetica-Bold", fontSize=11,
                            leading=14, textColor=azul, alignment=TA_CENTER)

    def encabezado(canvas, doc):
        canvas.saveState()
        ancho, alto = tamano
        x = margen
        if logo_path and os.path.exists(logo_path):
            canvas.drawImage(logo_path, x, alto - 2.5 * cm, width=1.9 * cm, height=1.9 * cm,
                             preserveAspectRatio=True, mask="auto")
            x += 2.3 * cm
        canvas.setFillColor(azul)
        canvas.setFont("Helvetica-Bold", 16)
        canvas.drawString(x, alto - 1.7 * cm, titulo)
        canvas.setStrokeColor(borde)
        canvas.line(margen, alto - 2.8 * cm, ancho - margen, alto - 2.8 * cm)
        canvas.restoreState()

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=tamano, leftMargin=margen, rightMargin=margen,
                            topMargin=3.2 * cm, bottomMargin=1.5 * cm, title=titulo)

    lado = (2.6 if horizontal else 2.3) * cm
    ancho_util = tamano[0] - 2 * margen
    ancho_img = 3.4 * cm
    ancho_txt = ancho_util / 2 - ancho_img
    columnas = [ancho_img, ancho_txt] * 2

    datos, estilos = [], [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ]
    for inicio in range(0, len(items), 2):
        fila = []
        for pos, (nombre, png) in enumerate(items[inicio:inicio + 2]):
            fila += [Image(io.BytesIO(png), width=lado, height=lado),
                     Paragraph(escape(str(nombre)), estilo)]
            estilos.append(("BOX", (pos * 2, len(datos)), (pos * 2 + 1, len(datos)), 0.5, borde))
        fila += [""] * (4 - len(fila))
        datos.append(fila)

    tabla = Table(datos, colWidths=columnas, rowHeights=[2.9 * cm] * len(datos))
    tabla.setStyle(TableStyle(estilos))
    doc.build([tabla], onFirstPage=encabezado, onLaterPages=encabezado)
    return buf.getvalue()


# ----------------------------------------------------------------------------
# API pública
# ----------------------------------------------------------------------------
def docx_a_pdf(docx_bytes, items=None, titulo="", horizontal=True, logo_path=None):
    """Devuelve (pdf_bytes, metodo_usado).
    items/titulo/horizontal/logo_path solo se usan en el respaldo con reportlab."""
    for metodo, funcion in (("Microsoft Word", _con_word), ("LibreOffice", _con_libreoffice)):
        try:
            pdf = funcion(docx_bytes)
        except Exception:
            pdf = None
        if pdf and pdf[:4] == b"%PDF":
            return pdf, metodo

    if items:
        return _pdf_reportlab(items, titulo, horizontal, logo_path), "diseño simplificado (reportlab)"
    raise RuntimeError(
        "No se pudo convertir a PDF: instala Microsoft Word + docx2pdf o LibreOffice."
    )
import io
import os
import re

import qrcode
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

AMARILLO = RGBColor(0xFF, 0xC1, 0x07)
NEGRO = RGBColor(0x12, 0x12, 0x12)
BLANCO = RGBColor(0xFF, 0xFF, 0xFF)
GRIS = RGBColor(0x75, 0x75, 0x75)
GRIS_CLARO = RGBColor(0xF2, 0xF2, 0xF2)

COLOR_NIVEL = {
    4: RGBColor(0xC6, 0x28, 0x28),
    3: RGBColor(0xEF, 0x6C, 0x00),
    2: RGBColor(0xF9, 0xA8, 0x25),
    1: RGBColor(0x2E, 0x7D, 0x32),
    0: RGBColor(0x61, 0x61, 0x61),
}

ETIQUETA_NIVEL = {
    4: "Nivel I · No aceptable",
    3: "Nivel II · Alto",
    2: "Nivel III · Mejorable",
    1: "Nivel IV · Aceptable",
    0: "Nivel sin determinar",
}

EMPRESA = "INGENIERÍA Y SUMINISTROS J&M S.A.S."
ANCHO, ALTO = Inches(13.333), Inches(7.5)

LOGO = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logo.png"
)

_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _limpio(t):
    return _CTRL.sub("", str(t))


def _recortar(t, n):
    t = _limpio(t).strip()
    return t if len(t) <= n else t[: n - 1].rstrip() + "…"


# ------------------------------------------------------------
# Primitivas
# ------------------------------------------------------------

def _fondo(slide, color):
    f = slide.background.fill
    f.solid()
    f.fore_color.rgb = color


def _rect(slide, x, y, w, h, color):
    r = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)
    r.fill.solid()
    r.fill.fore_color.rgb = color
    r.line.fill.background()
    return r


def _texto(slide, x, y, w, h, texto, size=18, bold=False, color=NEGRO,
           align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = _limpio(texto)
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color
    r.font.name = "Calibri"
    return tb


def _bullets(slide, x, y, w, h, items, color=NEGRO):
    items = [_limpio(i) for i in items if str(i).strip()]
    total = sum(len(i) for i in items)
    size = (24 if total < 260 else 22 if total < 380 else
            20 if total < 520 else 18 if total < 700 else 16)
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    for n, item in enumerate(items):
        p = tf.paragraphs[0] if n == 0 else tf.add_paragraph()
        p.space_after = Pt(10)
        marca = p.add_run()
        marca.text = "▪  "
        marca.font.size = Pt(size)
        marca.font.bold = True
        marca.font.color.rgb = AMARILLO
        r = p.add_run()
        r.text = item
        r.font.size = Pt(size)
        r.font.color.rgb = color
        r.font.name = "Calibri"
    return tb


def _tarjeta(slide, x, y, w, h, titulo, cuerpo, fill=GRIS_CLARO,
             c_tit=GRIS, c_cuerpo=NEGRO, size=18):
    forma = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    forma.fill.solid()
    forma.fill.fore_color.rgb = fill
    forma.line.fill.background()
    _texto(slide, x + Inches(0.2), y + Inches(0.1), w - Inches(0.4), Inches(0.4),
           titulo.upper(), size=12, bold=True, color=c_tit)
    _texto(slide, x + Inches(0.2), y + Inches(0.5), w - Inches(0.4), h - Inches(0.6),
           cuerpo, size=size, color=c_cuerpo)


def _nueva(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def _pie(slide, numero):
    _texto(slide, Inches(0.6), Inches(7.05), Inches(10), Inches(0.35),
           f"{EMPRESA}  ·  Sistema Integrado de Gestión HSEQ", size=11, color=GRIS)
    _texto(slide, Inches(11.7), Inches(7.05), Inches(1.0), Inches(0.35),
           str(numero), size=11, color=GRIS, align=PP_ALIGN.RIGHT)


def _encabezado(slide, titulo):
    _fondo(slide, BLANCO)
    _rect(slide, 0, 0, ANCHO, Inches(1.1), NEGRO)
    _rect(slide, 0, Inches(1.1), ANCHO, Inches(0.07), AMARILLO)
    _texto(slide, Inches(0.6), Inches(0.15), Inches(12.1), Inches(0.8),
           titulo, size=30, bold=True, color=AMARILLO, anchor=MSO_ANCHOR.MIDDLE)


def _notas(slide, texto):
    if texto:
        slide.notes_slide.notes_text_frame.text = _limpio(texto)


# ------------------------------------------------------------
# Diapositivas
# ------------------------------------------------------------

def _portada(prs, tema, nivel_p, categoria, duracion):
    s = _nueva(prs)
    _fondo(s, NEGRO)
    _rect(s, 0, 0, Inches(0.35), ALTO, AMARILLO)
    if os.path.exists(LOGO):
        try:
            s.shapes.add_picture(LOGO, Inches(10.9), Inches(0.5), width=Inches(1.9))
        except Exception:
            pass
    _texto(s, Inches(1.0), Inches(1.7), Inches(11), Inches(0.5),
           "CAPACITACIÓN HSEQ · MITIGACIÓN DE RIESGOS", size=16, bold=True, color=AMARILLO)
    _texto(s, Inches(1.0), Inches(2.3), Inches(11.3), Inches(2.4),
           tema, size=42, bold=True, color=BLANCO)
    _texto(s, Inches(1.0), Inches(4.9), Inches(11), Inches(0.5),
           f"Categoría: {categoria}   ·   {ETIQUETA_NIVEL.get(nivel_p, '')}   ·   "
           f"Duración estimada: {duracion} min", size=16, color=RGBColor(0xBD, 0xBD, 0xBD))
    _texto(s, Inches(1.0), Inches(6.6), Inches(11), Inches(0.4),
           EMPRESA, size=14, bold=True, color=AMARILLO)
    return s


def _slide_lista(prs, titulo, items, notas=""):
    s = _nueva(prs)
    _encabezado(s, titulo)
    _bullets(s, Inches(0.8), Inches(1.5), Inches(11.8), Inches(5.3), items)
    _pie(s, len(prs.slides))
    _notas(s, notas)
    return s


def _slide_riesgo(prs, c, item):
    s = _nueva(prs)
    _encabezado(s, "Riesgo identificado en la matriz")
    p = item["puntaje"]
    texto = _recortar(item["texto"], 380)

    _tarjeta(s, Inches(0.6), Inches(1.5), Inches(7.6), Inches(3.3),
             "Descripción del peligro / riesgo", texto,
             size=18 if len(texto) < 250 else 16)
    _tarjeta(s, Inches(8.5), Inches(1.5), Inches(4.2), Inches(1.5),
             "Nivel de riesgo", ETIQUETA_NIVEL.get(p, ""),
             fill=COLOR_NIVEL.get(p, COLOR_NIVEL[0]), c_tit=BLANCO, c_cuerpo=BLANCO, size=22)
    _tarjeta(s, Inches(8.5), Inches(3.2), Inches(4.2), Inches(1.6),
             "Clasificación", c["nombre"], size=22)

    controles = _recortar(c.get("controles_actuales", ""), 300)
    area = _recortar(c.get("area", ""), 120)
    if controles:
        _tarjeta(s, Inches(0.6), Inches(5.0), Inches(12.1), Inches(1.85),
                 "Controles existentes en la matriz", controles, size=16)
    else:
        _tarjeta(s, Inches(0.6), Inches(5.0), Inches(12.1), Inches(1.85),
                 "Propósito de esta capacitación" + (f" · Área: {area}" if area else ""),
                 "Fortalecer los controles del riesgo y reducir la probabilidad de un incidente.",
                 size=18)
    _pie(s, len(prs.slides))
    _notas(s, "Explique por qué este riesgo fue priorizado en la matriz y relaciónelo "
              "con las tareas reales del grupo.")


def _slide_qr(prs, link):
    s = _nueva(prs)
    _encabezado(s, "Registro de asistencia")
    _bullets(s, Inches(0.8), Inches(1.7), Inches(7.2), Inches(4.5), [
        "Escanee el código QR con su celular.",
        "Seleccione su nombre y confirme su asistencia.",
        "El registro es obligatorio para certificar la capacitación.",
    ])
    qr = qrcode.QRCode(box_size=10, border=2)
    qr.add_data(link)
    qr.make(fit=True)
    buf = io.BytesIO()
    qr.make_image(fill_color="black", back_color="white").save(buf)
    buf.seek(0)
    _rect(s, Inches(8.4), Inches(1.6), Inches(4.3), Inches(4.3), GRIS_CLARO)
    s.shapes.add_picture(buf, Inches(8.65), Inches(1.85), width=Inches(3.8))
    _texto(s, Inches(8.4), Inches(6.0), Inches(4.3), Inches(0.5),
           "Código QR de asistencia", size=13, color=GRIS, align=PP_ALIGN.CENTER)
    _pie(s, len(prs.slides))


def _slide_cierre(prs):
    s = _nueva(prs)
    _fondo(s, NEGRO)
    _rect(s, 0, 0, Inches(0.35), ALTO, AMARILLO)
    _texto(s, Inches(1.0), Inches(1.4), Inches(11), Inches(1.0),
           "¡Gracias por su participación!", size=40, bold=True, color=AMARILLO)
    _bullets(s, Inches(1.0), Inches(2.8), Inches(11), Inches(3.2), [
        "Aplique hoy lo aprendido en su labor.",
        "Reporte cualquier condición o acto inseguro.",
        "Ante la duda, detenga la tarea y consulte.",
        "Su seguridad y la de su equipo son lo primero.",
    ], color=BLANCO)
    _texto(s, Inches(1.0), Inches(6.6), Inches(11), Inches(0.4),
           EMPRESA, size=14, bold=True, color=AMARILLO)


# ------------------------------------------------------------
# Función principal
# ------------------------------------------------------------

def generar_presentacion(contenido, item, link_asistencia, duracion_min=60):
    """Devuelve los bytes de un .pptx listo para presentar."""
    prs = Presentation()
    prs.slide_width = ANCHO
    prs.slide_height = ALTO

    c = contenido

    _portada(prs, c["tema"], item["puntaje"], c["nombre"], duracion_min)

    _slide_lista(prs, "Objetivo", [
        c["objetivo"],
        f"Duración estimada: {duracion_min} minutos.",
        "Dirigido al personal expuesto a este riesgo.",
    ], "Presente el objetivo y la dinámica de la sesión.")

    _slide_riesgo(prs, c, item)

    _slide_lista(prs, "Conceptos clave", c["conceptos"],
                 "Asegúrese de que todos comprenden los términos antes de continuar.")
    _slide_lista(prs, "¿Qué puede pasar? Posibles consecuencias", c["consecuencias"],
                 "Relacione cada consecuencia con casos reales de la empresa o del sector.")
    _slide_lista(prs, "Medidas de control", c["controles"],
                 "Siga la jerarquía de controles: eliminación, sustitución, ingeniería, "
                 "administrativos y EPP.")
    _slide_lista(prs, "Elementos de protección personal", c["epp"],
                 "Muestre los EPP reales si es posible y enseñe a inspeccionarlos.")
    _slide_lista(prs, "Buenas prácticas en el trabajo", c["practicas"])
    _slide_lista(prs, "¿Qué hacer en caso de emergencia?", c["emergencia"],
                 "Recuerde los números de emergencia y el punto de encuentro del sitio.")
    _slide_lista(prs, "Marco normativo de referencia",
                 c["normas"] + ["Verifique la vigencia en el Normograma de la empresa."])

    preguntas = [
        "¿Qué peligro identificamos en nuestra actividad y qué consecuencias puede tener?",
        "¿Qué medidas de control aplicamos en la fuente, el medio y la persona?",
        "¿Qué EPP debo usar y cómo verifico su estado?",
        "¿Qué hago si ocurre un incidente o veo una condición insegura?",
    ]
    if c["conceptos"]:
        preguntas.append(f"Explique con sus palabras: {_recortar(c['conceptos'][0], 110)}")
    _slide_lista(prs, "Verificación de aprendizajes", preguntas,
                 "Dinámica de preguntas y respuestas; registre las dudas pendientes.")

    _slide_qr(prs, link_asistencia)
    _slide_cierre(prs)

    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()
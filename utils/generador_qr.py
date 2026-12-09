import io
import re
import zipfile
import unicodedata

import pandas as pd
import qrcode
from PIL import Image
from qrcode.constants import ERROR_CORRECT_H


def limpiar_nombre(texto: str) -> str:
    """Convierte un nombre en un nombre de archivo seguro (sin tildes ni símbolos)."""
    texto = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    texto = re.sub(r"[^A-Za-z0-9._-]+", "_", texto).strip("_")
    return texto or "qr"


def generar_qr_imagen(data, color_qr="#000000", color_fondo="#FFFFFF",
                      box_size=10, borde=4, logo_bytes=None):
    """Genera un QR (con corrección de error alta) y opcionalmente le incrusta un logo al centro."""
    qr = qrcode.QRCode(error_correction=ERROR_CORRECT_H, box_size=box_size, border=borde)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color=color_qr, back_color=color_fondo).convert("RGB")

    if logo_bytes:
        logo = Image.open(io.BytesIO(logo_bytes)).convert("RGBA")
        lado = min(img.size) // 4
        logo = logo.resize((lado, lado))
        pos = ((img.size[0] - lado) // 2, (img.size[1] - lado) // 2)
        img.paste(logo, pos, mask=logo)
    return img


def imagen_a_bytes(img) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def validar_csv(df: pd.DataFrame) -> pd.DataFrame:
    """Normaliza el CSV: exige 'nombre' y 'url'; 'tipo' es opcional."""
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    faltan = [c for c in ("nombre", "url") if c not in df.columns]
    if faltan:
        raise ValueError(f"Faltan columnas en el CSV: {', '.join(faltan)}")
    if "tipo" not in df.columns:
        df["tipo"] = "general"
    return df.dropna(subset=["nombre", "url"])[["nombre", "tipo", "url"]]


def generar_lote_zip(df: pd.DataFrame, **opciones) -> bytes:
    """Genera un QR por fila del CSV y los empaqueta en un ZIP."""
    buf = io.BytesIO()
    usados = {}
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for _, fila in df.iterrows():
            base = limpiar_nombre(fila["nombre"])
            n = usados.get(base, 0)
            usados[base] = n + 1
            nombre = base if n == 0 else f"{base}_{n}"  # evita nombres repetidos
            img = generar_qr_imagen(str(fila["url"]).strip(), **opciones)
            zf.writestr(f"{nombre}.png", imagen_a_bytes(img))
    return buf.getvalue()
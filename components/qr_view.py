import hashlib
import os
import uuid
import pandas as pd
import streamlit as st

from utils.generador_qr import (
    generar_qr_imagen, imagen_a_bytes, generar_lote_zip, validar_csv, limpiar_nombre
)
from utils.generador_docx_qr import (
    generar_docx_qr, validar_plantilla, crear_plantilla_base,
    plantilla_personalizada_existe, leer_plantilla_personalizada,
    guardar_plantilla_personalizada, eliminar_plantilla_personalizada,
)
from utils.generador_pdf_qr import docx_a_pdf
from utils.data_loader import (
    inicializar_historial_qr, guardar_registros_qr, cargar_historial_qr,
    obtener_imagen_qr, obtener_imagenes_qr
)

LOGO_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logo.png")

PLANTILLA_CSV = (
    "nombre,tipo,url\n"
    "formulario_encuesta,form,https://forms.gle/REEMPLAZA_CON_TU_LINK\n"
    "reglamento_interno_trabajo,pdf,https://drive.google.com/file/d/REEMPLAZA/view\n"
)


def _inyectar_estilos_qr():
    st.markdown("""
        <style>
            .stApp {
                background: radial-gradient(circle at top, #1c1c1c 0%, #0d0d0d 65%) !important;
            }
            div.stButton > button, div.stDownloadButton > button {
                transition: transform 0.15s ease, box-shadow 0.15s ease;
            }
            div.stButton > button:hover, div.stDownloadButton > button:hover {
                transform: translateY(-2px) scale(1.02);
                box-shadow: 0 6px 16px rgba(0,0,0,0.35);
            }
        </style>
    """, unsafe_allow_html=True)


def _leer_logo(usar_corporativo, archivo_subido):
    """Devuelve los bytes del logo a incrustar (el subido tiene prioridad) o None."""
    if archivo_subido is not None:
        return archivo_subido.getvalue()
    if usar_corporativo and os.path.exists(LOGO_PATH):
        with open(LOGO_PATH, "rb") as f:
            return f.read()
    return None


def _leer_csv_subido(archivo):
    for codificacion in ("utf-8-sig", "latin-1"):
        try:
            archivo.seek(0)
            return pd.read_csv(archivo, encoding=codificacion)
        except UnicodeDecodeError:
            continue
    raise ValueError("No se pudo leer el archivo. Guárdalo como CSV UTF-8.")


def _registrar_en_historial(registros):
    """Guarda los QR en la base de datos. Si falla, avisa pero no pierde el QR generado."""
    try:
        guardar_registros_qr(registros)
        return True
    except Exception as e:
        st.warning(f"⚠️ El QR se generó, pero no pudo registrarse en el historial: {e}")
        return False


def _registro(nombre, tipo, contenido, origen, opciones, usuario, imagen, lote_id=None):
    return {
        "lote_id": lote_id,
        "nombre": nombre,
        "tipo": tipo,
        "contenido": contenido,
        "origen": origen,
        "color_qr": opciones["color_qr"],
        "color_fondo": opciones["color_fondo"],
        "con_logo": opciones["logo_bytes"] is not None,
        "generado_por": usuario.get("nombre"),
        "imagen": imagen,
    }


def _render_historial(usuario, es_admin):
    st.markdown("Consulta todos los códigos QR generados. "
                + ("Como administrador ves los de todos los usuarios." if es_admin
                   else "Aquí ves los códigos QR que has generado tú."))

    df = cargar_historial_qr(None if es_admin else usuario.get("nombre"))

    if df.empty:
        st.info("Aún no hay códigos QR en el historial.")
        return

    df["fecha_generacion"] = pd.to_datetime(df["fecha_generacion"])

    # --- Resumen ---
    hoy = pd.Timestamp.now().normalize()
    c1, c2, c3 = st.columns(3)
    c1.metric("Total generados", len(df))
    c2.metric("Generados hoy", int((df["fecha_generacion"] >= hoy).sum()))
    c3.metric("Lotes", int(df["lote_id"].dropna().nunique()))

    # --- Filtros ---
    f1, f2, f3 = st.columns([2, 1, 2])
    with f1:
        busqueda = st.text_input("🔎 Buscar por nombre o contenido", key="qr_h_busqueda")
    with f2:
        origen = st.selectbox("Origen", ["Todos", "individual", "lote"], key="qr_h_origen")
    with f3:
        rango = st.date_input(
            "Rango de fechas",
            value=(df["fecha_generacion"].min().date(), df["fecha_generacion"].max().date()),
            key="qr_h_fechas",
        )

    filtrado = df
    if busqueda.strip():
        patron = busqueda.strip()
        filtrado = filtrado[
            filtrado["nombre"].str.contains(patron, case=False, na=False, regex=False)
            | filtrado["contenido"].str.contains(patron, case=False, na=False, regex=False)
        ]
    if origen != "Todos":
        filtrado = filtrado[filtrado["origen"] == origen]
    if isinstance(rango, (tuple, list)) and len(rango) == 2:
        inicio, fin = pd.Timestamp(rango[0]), pd.Timestamp(rango[1]) + pd.Timedelta(days=1)
        filtrado = filtrado[(filtrado["fecha_generacion"] >= inicio) & (filtrado["fecha_generacion"] < fin)]

    if filtrado.empty:
        st.warning("No hay resultados con esos filtros.")
        return

    columnas = ["id", "fecha_generacion", "nombre", "tipo", "origen", "contenido", "lote_id"]
    if es_admin:
        columnas.insert(5, "generado_por")
    st.dataframe(
        filtrado[columnas].rename(columns={
            "id": "ID", "fecha_generacion": "Fecha", "nombre": "Nombre", "tipo": "Tipo",
            "origen": "Origen", "contenido": "Enlace / texto", "generado_por": "Generado por",
            "lote_id": "Lote",
        }),
        width="stretch", hide_index=True,
    )

    st.download_button(
        "📄 Descargar historial (CSV)",
        data=filtrado[columnas].to_csv(index=False).encode("utf-8-sig"),
        file_name="historial_qr.csv",
        mime="text/csv",
        key="qr_h_dl_csv",
    )

    # --- Ver un QR del historial ---
    st.markdown("---")
    st.subheader("👁️ Ver un QR del historial")
    opciones_ids = filtrado["id"].tolist()
    etiquetas = {
        int(r.id): f"#{int(r.id)} · {r.nombre} · {r.fecha_generacion:%d/%m/%Y %H:%M}"
        for r in filtrado.itertuples()
    }
    elegido = st.selectbox("Selecciona un código QR", opciones_ids,
                           format_func=lambda i: etiquetas[int(i)], key="qr_h_sel")
    imagen = obtener_imagen_qr(elegido)
    fila = filtrado[filtrado["id"] == elegido].iloc[0]
    col_img, col_info = st.columns([1, 2])
    with col_img:
        if imagen:
            st.image(imagen, width=260)
        else:
            st.warning("Este registro no tiene imagen guardada.")
    with col_info:
        st.markdown(f"**Nombre:** {fila['nombre']}")
        st.markdown(f"**Tipo:** {fila['tipo']}  ·  **Origen:** {fila['origen']}")
        st.markdown(f"**Contenido:** {fila['contenido']}")
        st.markdown(f"**Fecha:** {fila['fecha_generacion']:%d/%m/%Y %H:%M}")
        if es_admin:
            st.markdown(f"**Generado por:** {fila['generado_por']}")
        if imagen:
            st.download_button(
                "📥 Descargar QR (PNG)", data=imagen,
                file_name=f"{limpiar_nombre(fila['nombre'])}.png", mime="image/png",
                type="primary", key="qr_h_dl_png",
            )


def _items_qr(seleccion):
    """seleccion: tupla de (id, nombre) -> lista de (nombre, bytes_png)."""
    imagenes = obtener_imagenes_qr([i for i, _ in seleccion])
    return [(nombre, imagenes[i]) for i, nombre in seleccion if i in imagenes]


@st.cache_data(show_spinner="Generando documento Word...")
def _crear_docx(seleccion, titulo, orientacion, plantilla_bytes):
    """Se cachea para no regenerar el .docx en cada rerun.
    plantilla_bytes=None -> plantilla corporativa."""
    items = _items_qr(seleccion)
    return generar_docx_qr(items, titulo, orientacion, plantilla_bytes), len(items)


@st.cache_data(show_spinner=False)
def _plantilla_base():
    return crear_plantilla_base()


MIME_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
ORIENTACIONES = {"Horizontal": "horizontal", "Vertical": "vertical", "Según la plantilla": "plantilla"}


def _render_plantilla():
    """Permite adjuntar la plantilla .docx. Devuelve (bytes | None, descripcion)."""
    plantilla_bytes, origen = None, "Plantilla corporativa (por defecto)"

    with st.expander("📎 Plantilla del documento (adjuntar la tuya)", expanded=False):
        st.markdown(
            "Adjunta un Word **.docx** y se usará como base del documento. "
            "Marcadores opcionales dentro de tu plantilla:\n\n"
            "- `{{TITULO}}` → se reemplaza por el título (encabezado o cuerpo).\n"
            "- `{{QR}}` → aquí se coloca la cuadrícula de QR (en un párrafo del cuerpo, no dentro de una tabla).\n\n"
            "Si no pones `{{QR}}`, la cuadrícula se agrega al final de tu documento."
        )
        st.download_button(
            "📥 Descargar plantilla base (con marcadores)", data=_plantilla_base(),
            file_name="plantilla_base_qr.docx", mime=MIME_DOCX, key="qr_d_dl_base",
        )
        subida = st.file_uploader("Adjuntar plantilla (.docx)", type=["docx"], key="qr_d_plantilla_up")

        if subida is not None:
            try:
                contenido = subida.getvalue()
                validar_plantilla(contenido)
                plantilla_bytes, origen = contenido, f"Plantilla adjuntada: {subida.name}"
                if st.button("💾 Guardar como plantilla predeterminada", key="qr_d_guardar_pl"):
                    guardar_plantilla_personalizada(contenido)
                    st.success("Plantilla guardada. Se usará siempre que no adjuntes otra.")
            except ValueError as e:
                st.error(f"⚠️ {e}")

        if plantilla_personalizada_existe():
            if plantilla_bytes is None:
                plantilla_bytes, origen = leer_plantilla_personalizada(), "Plantilla personalizada guardada"
            if st.button("🗑️ Quitar plantilla guardada (volver a la corporativa)", key="qr_d_quitar_pl"):
                eliminar_plantilla_personalizada()
                st.rerun()

    st.caption(f"Plantilla en uso: **{origen}**")
    return plantilla_bytes


def _render_documento(usuario, es_admin):
    st.markdown(
        "Elige códigos QR ya creados y genera un documento con tu plantilla "
        "(logo, título en el encabezado y el nombre junto a cada QR). "
        "Puedes descargarlo en **Word (.docx)** y en **PDF**."
    )

    plantilla_bytes = _render_plantilla()

    df = cargar_historial_qr(None if es_admin else usuario.get("nombre"))
    if df.empty:
        st.info("Aún no hay códigos QR en el historial. Genera algunos en las otras pestañas.")
        return

    df["fecha_generacion"] = pd.to_datetime(df["fecha_generacion"])
    etiquetas = {
        int(r.id): f"#{int(r.id)} · {r.nombre} · {r.fecha_generacion:%d/%m/%Y %H:%M}"
        for r in df.itertuples()
    }
    nombres = {int(r.id): str(r.nombre) for r in df.itertuples()}
    todos_ids = list(etiquetas.keys())

    # --- Selección de QR ---
    b1, b2, _ = st.columns([1.2, 1.2, 4])
    b1.button("☑️ Seleccionar todos", key="qr_d_todos",
              on_click=lambda: st.session_state.update(qr_d_sel=todos_ids))
    b2.button("🧹 Limpiar selección", key="qr_d_limpiar",
              on_click=lambda: st.session_state.update(qr_d_sel=[]))

    seleccion = st.multiselect(
        "Códigos QR a incluir (puedes escribir para buscar por nombre)",
        options=todos_ids,
        format_func=lambda i: etiquetas[int(i)],
        key="qr_d_sel",
        help="Aparecerán en el documento en el mismo orden en que los selecciones.",
    )

    # --- Opciones del documento ---
    c1, c2 = st.columns([3, 2])
    with c1:
        titulo = st.text_input("Título del encabezado", value="POLÍTICAS CORPORATIVAS",
                               key="qr_d_titulo")
    with c2:
        etiqueta_orient = st.radio("Orientación de las páginas", list(ORIENTACIONES),
                                   horizontal=True, key="qr_d_orient")
    orientacion = ORIENTACIONES[etiqueta_orient]

    if not seleccion:
        st.info("Selecciona al menos un código QR para generar el documento.")
        return
    if not titulo.strip():
        st.warning("Escribe un título para el encabezado.")
        return

    # --- Generación automática del Word ---
    seleccion_t = tuple((int(i), nombres[int(i)]) for i in seleccion)
    try:
        docx_bytes, cantidad = _crear_docx(seleccion_t, titulo.strip(), orientacion, plantilla_bytes)
    except Exception as e:
        st.error(f"⚠️ No se pudo generar el documento: {e}")
        return

    st.success(f"✅ Documento listo con {cantidad} código(s) QR.")

    col_w, col_p = st.columns(2)
    with col_w:
        st.download_button(
            "📥 Descargar documento (.docx)",
            data=docx_bytes,
            file_name=f"{limpiar_nombre(titulo)}.docx",
            mime=MIME_DOCX,
            type="primary",
            key="qr_d_descargar",
            width="stretch",
        )

    # --- PDF (se genera al pulsar, porque convertir puede tardar unos segundos) ---
    firma = hashlib.md5(docx_bytes).hexdigest()
    with col_p:
        if st.button("📑 Preparar PDF", key="qr_d_pdf_btn", width="stretch"):
            with st.spinner("Convirtiendo a PDF..."):
                try:
                    pdf_bytes, metodo = docx_a_pdf(
                        docx_bytes,
                        items=_items_qr(seleccion_t),
                        titulo=titulo.strip(),
                        horizontal=(orientacion != "vertical"),
                        logo_path=LOGO_PATH,
                    )
                    st.session_state["qr_d_pdf"] = {"firma": firma, "bytes": pdf_bytes, "metodo": metodo}
                except Exception as e:
                    st.session_state.pop("qr_d_pdf", None)
                    st.error(f"⚠️ No se pudo generar el PDF: {e}")

    estado_pdf = st.session_state.get("qr_d_pdf")
    if estado_pdf and estado_pdf["firma"] == firma:
        st.download_button(
            "📥 Descargar documento (.pdf)",
            data=estado_pdf["bytes"],
            file_name=f"{limpiar_nombre(titulo)}.pdf",
            mime="application/pdf",
            type="primary",
            key="qr_d_descargar_pdf",
        )
        st.caption(f"PDF generado con: {estado_pdf['metodo']}.")

def render_qr(volver_dashboard_callback):
    _inyectar_estilos_qr()

    usuario = st.session_state.get("usuario_actual") or {}
    es_admin = usuario.get("rol") in ["Super Admin", "Admin"]

    # Crea la tabla del historial una sola vez por sesión
    if not st.session_state.get("qr_tabla_lista"):
        try:
            inicializar_historial_qr()
            st.session_state["qr_tabla_lista"] = True
        except Exception as e:
            st.error(f"⚠️ No se pudo preparar la tabla del historial de QR: {e}")

    if st.button("⬅️ Volver al Dashboard General", on_click=volver_dashboard_callback):
        pass

    col_l1, col_l2 = st.columns([1.2, 6])
    with col_l1:
        try:
            st.image("logo.png", width=140)
        except Exception:
            pass
    with col_l2:
        st.markdown("<h4 style='color: #FFC107; margin-bottom: 0;'>INGENIERÍA Y SUMINISTROS J&M S.A.S.</h4>", unsafe_allow_html=True)
        st.title("🔳 Generador de Códigos QR")

    st.markdown("Crea códigos QR para enlaces, formularios o documentos (reglamentos, PDFs, etc.), de uno en uno o en lote desde un CSV. Cada QR generado queda registrado en el historial.")

    # --- Opciones de diseño compartidas por las pestañas de generación ---
    with st.expander("🎨 Opciones de diseño", expanded=False):
        c1, c2, c3 = st.columns(3)
        with c1:
            color_qr = st.color_picker("Color del QR", "#000000", key="qr_color")
        with c2:
            color_fondo = st.color_picker("Color de fondo", "#FFFFFF", key="qr_fondo")
        with c3:
            tamano = st.slider("Tamaño del módulo (px)", 6, 20, 10, key="qr_tam")
        usar_logo = st.checkbox("Incrustar logo corporativo en el centro", value=False, key="qr_usar_logo")
        logo_subido = st.file_uploader("…o sube otro logo (PNG)", type=["png"], key="qr_logo_up")
        st.caption("Para que el QR se escanee bien, usa un color oscuro sobre un fondo claro.")

    opciones = {
        "color_qr": color_qr,
        "color_fondo": color_fondo,
        "box_size": tamano,
        "logo_bytes": _leer_logo(usar_logo, logo_subido),
    }

    tab_uno, tab_lote, tab_hist, tab_doc = st.tabs(
        ["🔹 QR individual", "📚 Lote desde CSV", "🕘 Historial", "📄 Documento Word / PDF"]
    )

    # ---------------- QR individual ----------------
    with tab_uno:
        contenido = st.text_input("Enlace o texto del QR", placeholder="https://...", key="qr_contenido")
        c_nom, c_tipo = st.columns(2)
        with c_nom:
            nombre = st.text_input("Nombre del archivo", value="codigo_qr", key="qr_nombre")
        with c_tipo:
            tipo = st.selectbox("Tipo de contenido", ["enlace", "pdf", "form", "texto", "otro"], key="qr_tipo")

        if st.button("🔳 Generar QR", type="primary", key="qr_btn_uno", disabled=not contenido.strip()):
            img_bytes = imagen_a_bytes(generar_qr_imagen(contenido.strip(), **opciones))
            _registrar_en_historial([
                _registro(nombre.strip() or "codigo_qr", tipo, contenido.strip(),
                          "individual", opciones, usuario, img_bytes)
            ])
            st.session_state["qr_ultimo"] = {"nombre": nombre, "bytes": img_bytes}

        ultimo = st.session_state.get("qr_ultimo")
        if ultimo:
            st.success("✅ QR generado y registrado en el historial.")
            col_img, col_info = st.columns([1, 2])
            with col_img:
                st.image(ultimo["bytes"], width=260)
            with col_info:
                st.download_button(
                    "📥 Descargar QR (PNG)",
                    data=ultimo["bytes"],
                    file_name=f"{limpiar_nombre(ultimo['nombre'])}.png",
                    mime="image/png",
                    type="primary",
                    key="qr_dl_uno",
                )
        elif not contenido.strip():
            st.info("Escribe un enlace o texto y pulsa «Generar QR».")

    # ---------------- Lote desde CSV ----------------
    with tab_lote:
        st.markdown("El CSV debe tener las columnas **nombre**, **url** y, opcionalmente, **tipo**.")
        st.download_button(
            "📄 Descargar plantilla CSV",
            data=PLANTILLA_CSV.encode("utf-8-sig"),
            file_name="contenido.csv",
            mime="text/csv",
            key="qr_dl_plantilla",
        )

        archivo = st.file_uploader("Sube tu archivo CSV", type=["csv"], key="qr_csv")

        if archivo is not None:
            try:
                df = validar_csv(_leer_csv_subido(archivo))
            except Exception as e:
                st.error(f"⚠️ {e}")
                df = None

            if df is not None and df.empty:
                st.warning("El CSV no tiene filas válidas.")
            elif df is not None:
                st.dataframe(df, width="stretch", hide_index=True)

                if st.button(f"⚙️ Generar {len(df)} códigos QR", type="primary", key="qr_btn_lote"):
                    with st.spinner("Generando códigos QR..."):
                        lote_id = uuid.uuid4().hex[:8]
                        previas, registros = [], []
                        for _, f in df.iterrows():
                            img_bytes = imagen_a_bytes(generar_qr_imagen(str(f["url"]).strip(), **opciones))
                            previas.append((str(f["nombre"]), img_bytes))
                            registros.append(_registro(
                                str(f["nombre"]), str(f["tipo"]), str(f["url"]).strip(),
                                "lote", opciones, usuario, img_bytes, lote_id=lote_id,
                            ))
                        _registrar_en_historial(registros)
                        st.session_state["qr_zip"] = generar_lote_zip(df, **opciones)
                        st.session_state["qr_previas"] = previas

        if st.session_state.get("qr_zip"):
            st.success("✅ Códigos QR generados y registrados en el historial.")
            st.download_button(
                "📦 Descargar todos (ZIP)",
                data=st.session_state["qr_zip"],
                file_name="codigos_qr.zip",
                mime="application/zip",
                type="primary",
                key="qr_dl_zip",
            )
            columnas = st.columns(3)
            for i, (nom, datos) in enumerate(st.session_state.get("qr_previas", [])):
                with columnas[i % 3]:
                    st.image(datos, caption=nom, width="stretch")

    # ---------------- Historial ----------------
    with tab_hist:
        _render_historial(usuario, es_admin)

    # ---------------- Documento Word ----------------
    with tab_doc:
        _render_documento(usuario, es_admin)
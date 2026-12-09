
import streamlit as st
from textwrap import dedent


def limpiar_html(html: str) -> str:
    html = dedent(str(html))

    lineas = [
        linea.strip()
        for linea in html.splitlines()
    ]

    return "\n".join(
        linea for linea in lineas if linea
    )


def render_html(html: str, **kwargs):
    contenido = limpiar_html(html)

    st.markdown(
        contenido,
        unsafe_allow_html=True,
        **kwargs
    )

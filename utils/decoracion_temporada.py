# ============================================================
# DECORACIÓN TEMPORAL DEL SISTEMA
# INGENIERÍA Y SUMINISTROS J&M S.A.S.
#
# NAVIDAD:
#   01 de noviembre -> 31 de diciembre
#
# No utiliza imágenes externas.
# No requiere Internet.
# No bloquea botones ni formularios.
# ============================================================

import re
from datetime import date
from textwrap import dedent

import streamlit as st


# ============================================================
# CONFIGURACIÓN
# ============================================================

MES_INICIO_NAVIDAD = 11
DIA_INICIO_NAVIDAD = 1

MES_FIN_NAVIDAD = 12
DIA_FIN_NAVIDAD = 31


# ============================================================
# COMPROBAR SI ESTAMOS EN TEMPORADA NAVIDEÑA
# ============================================================

def es_temporada_navidad():

    hoy = date.today()

    inicio = date(
        hoy.year,
        MES_INICIO_NAVIDAD,
        DIA_INICIO_NAVIDAD
    )

    fin = date(
        hoy.year,
        MES_FIN_NAVIDAD,
        DIA_FIN_NAVIDAD
    )

    return inicio <= hoy <= fin


# ============================================================
# RENDERIZAR DECORACIÓN
# ============================================================

def render_decoracion_navidad():

    # Fuera de noviembre-diciembre no muestra nada.
    if not es_temporada_navidad():
        return

    html_navidad = dedent("""
    <style>

        /* ==================================================
           CAPA GENERAL
           ================================================== */

        .jm-navidad-layer {
            position: fixed;
            top: 0;
            left: 0;

            width: 100vw;
            height: 100vh;

            pointer-events: none;

            z-index: 999999;

            overflow: hidden;
        }


        /* ==================================================
           BORDE SUPERIOR
           ================================================== */

        .jm-navidad-top {
            position: fixed;

            top: 0;
            left: 0;

            width: 100%;
            height: 9px;

            background:
                repeating-linear-gradient(
                    90deg,
                    #c62828 0px,
                    #c62828 35px,
                    #087f3f 35px,
                    #087f3f 70px,
                    #f6c945 70px,
                    #f6c945 105px
                );

            box-shadow:
                0 2px 12px rgba(255, 193, 7, .65);

            z-index: 999999;
        }


        /* ==================================================
           BORDE INFERIOR
           ================================================== */

        .jm-navidad-bottom {
            position: fixed;

            bottom: 0;
            left: 0;

            width: 100%;
            height: 7px;

            background:
                repeating-linear-gradient(
                    90deg,
                    #087f3f 0px,
                    #087f3f 35px,
                    #c62828 35px,
                    #c62828 70px,
                    #f6c945 70px,
                    #f6c945 105px
                );

            box-shadow:
                0 -2px 12px rgba(255, 193, 7, .55);

            z-index: 999999;
        }


        /* ==================================================
           GUIRNALDA
           ================================================== */

        .jm-guirnalda {
            position: fixed;

            top: 5px;
            left: 0;

            width: 100%;
            height: 48px;

            display: flex;

            justify-content: space-around;

            align-items: flex-start;

            z-index: 999998;
        }


        /* Cable */

        .jm-cable {
            position: absolute;

            top: 5px;
            left: 0;

            width: 100%;
            height: 28px;

            border-top: 3px solid #222;

            border-radius: 50%;
        }


        /* ==================================================
           LUCES
           ================================================== */

        .jm-luz {
            position: relative;

            width: 12px;
            height: 12px;

            margin-top: 10px;

            border-radius: 50%;

            box-shadow:
                0 0 7px currentColor,
                0 0 15px currentColor;

            animation:
                jm-parpadeo 1.4s infinite alternate;
        }


        .jm-luz-roja {
            background: #e63946;
            color: #e63946;
        }


        .jm-luz-verde {
            background: #2a9d8f;
            color: #2a9d8f;

            animation-delay: .25s;
        }


        .jm-luz-amarilla {
            background: #ffd166;
            color: #ffd166;

            animation-delay: .5s;
        }


        .jm-luz-azul {
            background: #4dabf7;
            color: #4dabf7;

            animation-delay: .75s;
        }


        .jm-luz-morada {
            background: #c77dff;
            color: #c77dff;

            animation-delay: 1s;
        }


        @keyframes jm-parpadeo {

            from {
                opacity: .35;
                transform: scale(.8);
            }

            to {
                opacity: 1;
                transform: scale(1.15);
            }

        }


        /* ==================================================
           PAPÁ NOEL
           ================================================== */

        .jm-santa {

            position: fixed;

            top: 22px;

            left: -500px;

            display: flex;

            align-items: center;

            gap: 0;

            white-space: nowrap;

            z-index: 1000000;

            filter:
                drop-shadow(
                    0 4px 5px rgba(0,0,0,.6)
                );

            animation:
                jm-santa-vuelo 22s linear infinite;
        }


        .jm-reno {

            font-size: 42px;

            display: inline-block;

            animation:
                jm-reno-movimiento
                .8s ease-in-out infinite alternate;
        }


        .jm-reno:nth-child(2) {
            animation-delay: .2s;
        }


        .jm-trineo {

            font-size: 53px;

            display: inline-block;
        }


        .jm-papa {

            font-size: 48px;

            display: inline-block;

            animation:
                jm-papa-movimiento
                .7s ease-in-out infinite alternate;
        }


        @keyframes jm-santa-vuelo {

            0% {
                left: -500px;
                transform: translateY(0);
            }

            10% {
                transform: translateY(-4px);
            }

            20% {
                transform: translateY(2px);
            }

            30% {
                transform: translateY(-3px);
            }

            40% {
                transform: translateY(2px);
            }

            50% {
                transform: translateY(-4px);
            }

            60% {
                transform: translateY(2px);
            }

            70% {
                transform: translateY(-3px);
            }

            80% {
                transform: translateY(2px);
            }

            90% {
                transform: translateY(-4px);
            }

            100% {
                left: 110vw;
                transform: translateY(0);
            }
        }


        @keyframes jm-reno-movimiento {

            from {
                transform: translateY(0);
            }

            to {
                transform: translateY(-5px);
            }

        }


        @keyframes jm-papa-movimiento {

            from {
                transform: rotate(-3deg);
            }

            to {
                transform: rotate(3deg);
            }

        }


        /* ==================================================
           NIEVE
           ================================================== */

        .jm-nieve {

            position: fixed;

            top: -30px;

            color: white;

            font-size: 16px;

            opacity: .85;

            z-index: 999997;

            animation:
                jm-caer-nieve
                linear infinite;
        }


        .n1 {
            left: 5%;
            animation-duration: 10s;
        }

        .n2 {
            left: 12%;
            animation-duration: 13s;
            animation-delay: 2s;
        }

        .n3 {
            left: 20%;
            animation-duration: 9s;
            animation-delay: 4s;
        }

        .n4 {
            left: 29%;
            animation-duration: 15s;
            animation-delay: 1s;
        }

        .n5 {
            left: 38%;
            animation-duration: 11s;
            animation-delay: 5s;
        }

        .n6 {
            left: 47%;
            animation-duration: 14s;
            animation-delay: 3s;
        }

        .n7 {
            left: 56%;
            animation-duration: 10s;
            animation-delay: 7s;
        }

        .n8 {
            left: 64%;
            animation-duration: 16s;
            animation-delay: 1s;
        }

        .n9 {
            left: 73%;
            animation-duration: 12s;
            animation-delay: 4s;
        }

        .n10 {
            left: 81%;
            animation-duration: 9s;
            animation-delay: 2s;
        }

        .n11 {
            left: 90%;
            animation-duration: 14s;
            animation-delay: 6s;
        }

        .n12 {
            left: 96%;
            animation-duration: 11s;
            animation-delay: 8s;
        }


        @keyframes jm-caer-nieve {

            0% {
                transform:
                    translateY(-30px)
                    rotate(0deg);

                opacity: 0;
            }

            10% {
                opacity: .9;
            }

            50% {
                transform:
                    translateY(50vh)
                    translateX(30px)
                    rotate(180deg);
            }

            100% {
                transform:
                    translateY(110vh)
                    translateX(-20px)
                    rotate(360deg);

                opacity: .15;
            }

        }


        /* ==================================================
           ESQUINAS
           ================================================== */

        .jm-esquina {

            position: fixed;

            font-size: 42px;

            z-index: 999996;

            filter:
                drop-shadow(
                    0 3px 5px rgba(0,0,0,.5)
                );
        }


        .jm-esquina.tl {
            top: 40px;
            left: 8px;
        }


        .jm-esquina.tr {
            top: 40px;
            right: 8px;
        }


        .jm-esquina.bl {
            bottom: 12px;
            left: 8px;
        }


        .jm-esquina.br {
            bottom: 12px;
            right: 8px;
        }


        /* ==================================================
           CAMPANAS
           ================================================== */

        .jm-campana {

            position: fixed;

            top: 48%;

            font-size: 28px;

            z-index: 999996;

            animation:
                jm-campana-mov
                2s ease-in-out infinite alternate;
        }


        .jm-campana.izquierda {
            left: 6px;
        }


        .jm-campana.derecha {
            right: 6px;
        }


        @keyframes jm-campana-mov {

            from {
                transform: rotate(-8deg);
            }

            to {
                transform: rotate(8deg);
            }

        }


        /* ==================================================
           BRILLOS
           ================================================== */

        .jm-brillo {

            position: fixed;

            color: #FFD54F;

            font-size: 15px;

            animation:
                jm-brillar
                2s ease-in-out infinite alternate;

            z-index: 999995;
        }


        .b1 {
            top: 80px;
            left: 18%;
        }


        .b2 {
            top: 140px;
            left: 76%;

            animation-delay: .5s;
        }


        .b3 {
            top: 70%;
            left: 9%;

            animation-delay: 1s;
        }


        .b4 {
            top: 65%;
            right: 10%;

            animation-delay: 1.5s;
        }


        @keyframes jm-brillar {

            from {
                opacity: .25;
                transform: scale(.7);
            }

            to {
                opacity: 1;
                transform: scale(1.25);
            }

        }


        /* ==================================================
           MENSAJE NAVIDEÑO
           ================================================== */

        .jm-saludo-navidad {

            position: fixed;

            right: 22px;
            bottom: 18px;

            padding: 8px 13px;

            background:
                linear-gradient(
                    135deg,
                    rgba(20,20,20,.93),
                    rgba(50,20,20,.93)
                );

            border:
                1px solid rgba(255,193,7,.55);

            border-radius: 14px;

            color: #f5f5f5;

            font-size: 11px;

            box-shadow:
                0 5px 20px rgba(0,0,0,.35);

            z-index: 999995;
        }


        .jm-saludo-navidad strong {
            color: #FFC107;
        }


        /* ==================================================
           RESPONSIVE
           ================================================== */

        @media (max-width: 900px) {

            .jm-santa {
                font-size: 35px;
            }

            .jm-papa {
                font-size: 34px;
            }

            .jm-reno {
                font-size: 31px;
            }

            .jm-trineo {
                font-size: 40px;
            }

            .jm-esquina {
                font-size: 30px;
            }

        }


        @media (max-width: 600px) {

            .jm-luz {
                width: 9px;
                height: 9px;
            }

            .jm-esquina {
                font-size: 24px;
            }

            .jm-campana {
                display: none;
            }

            .jm-saludo-navidad {
                display: none;
            }

        }


        /* ==================================================
           REDUCIR ANIMACIONES SI EL SISTEMA LO SOLICITA
           ================================================== */

        @media (prefers-reduced-motion: reduce) {

            .jm-santa,
            .jm-nieve,
            .jm-luz,
            .jm-campana,
            .jm-brillo {
                animation: none !important;
            }

        }

    </style>


    <!-- =====================================================
         CAPA VISUAL
         ===================================================== -->

    <div class="jm-navidad-layer">

        <!-- BORDES -->

        <div class="jm-navidad-top"></div>

        <div class="jm-navidad-bottom"></div>


        <!-- =================================================
             GUIRNALDA
             ================================================= -->

        <div class="jm-guirnalda">

            <div class="jm-cable"></div>

            <div class="jm-luz jm-luz-roja"></div>
            <div class="jm-luz jm-luz-verde"></div>
            <div class="jm-luz jm-luz-amarilla"></div>
            <div class="jm-luz jm-luz-azul"></div>
            <div class="jm-luz jm-luz-roja"></div>
            <div class="jm-luz jm-luz-verde"></div>
            <div class="jm-luz jm-luz-amarilla"></div>
            <div class="jm-luz jm-luz-azul"></div>
            <div class="jm-luz jm-luz-morada"></div>
            <div class="jm-luz jm-luz-roja"></div>
            <div class="jm-luz jm-luz-verde"></div>
            <div class="jm-luz jm-luz-amarilla"></div>
            <div class="jm-luz jm-luz-azul"></div>
            <div class="jm-luz jm-luz-roja"></div>
            <div class="jm-luz jm-luz-verde"></div>
            <div class="jm-luz jm-luz-amarilla"></div>
            <div class="jm-luz jm-luz-morada"></div>
            <div class="jm-luz jm-luz-azul"></div>
            <div class="jm-luz jm-luz-roja"></div>
            <div class="jm-luz jm-luz-verde"></div>

        </div>


        <!-- =================================================
             PAPÁ NOEL EN TRINEO CON RENOS
             ================================================= -->

        <div class="jm-santa">

            <span class="jm-reno">🦌</span>

            <span class="jm-reno">🦌</span>

            <span class="jm-trineo">🛷</span>

            <span class="jm-papa">🎅</span>

        </div>


        <!-- =================================================
             NIEVE
             ================================================= -->

        <span class="jm-nieve n1">❄</span>
        <span class="jm-nieve n2">❄</span>
        <span class="jm-nieve n3">✦</span>
        <span class="jm-nieve n4">❄</span>
        <span class="jm-nieve n5">❅</span>
        <span class="jm-nieve n6">❄</span>
        <span class="jm-nieve n7">✦</span>
        <span class="jm-nieve n8">❅</span>
        <span class="jm-nieve n9">❄</span>
        <span class="jm-nieve n10">✦</span>
        <span class="jm-nieve n11">❄</span>
        <span class="jm-nieve n12">❅</span>


        <!-- =================================================
             ESQUINAS
             ================================================= -->

        <div class="jm-esquina tl">
            🎄
        </div>

        <div class="jm-esquina tr">
            🎁
        </div>

        <div class="jm-esquina bl">
            🎁
        </div>

        <div class="jm-esquina br">
            🎄
        </div>


        <!-- CAMPANAS -->

        <div class="jm-campana izquierda">
            🔔
        </div>

        <div class="jm-campana derecha">
            🔔
        </div>


        <!-- BRILLOS -->

        <div class="jm-brillo b1">✦</div>
        <div class="jm-brillo b2">✧</div>
        <div class="jm-brillo b3">✦</div>
        <div class="jm-brillo b4">✧</div>


        <!-- MENSAJE -->

        <div class="jm-saludo-navidad">

            🎄

            <strong>
                Temporada Navideña J&M
            </strong>

            🎅

            <br>

            <span>
                Ingeniería y Suministros J&M S.A.S.
            </span>

        </div>

    </div>
    """)

    # ========================================================
    # IMPORTANTE:
    # Markdown corta un bloque HTML en la primera línea en
    # blanco y trata como código las líneas con sangría que
    # vienen después. Por eso se eliminan los comentarios
    # HTML, la sangría y las líneas vacías antes de enviarlo.
    # ========================================================

    html_limpio = re.sub(
        r"<!--.*?-->",
        "",
        html_navidad,
        flags=re.DOTALL
    )

    html_limpio = "\n".join(
        linea.strip()
        for linea in html_limpio.splitlines()
        if linea.strip()
    )

    st.markdown(
        html_limpio,
        unsafe_allow_html=True
    )
"""
Fuentes de consulta del agente de vigilancia normativa.

Estructura:
    ENTIDADES_PUBLICAS   -> listado de organizaciones públicas que se pueden
                            elegir en el dashboard (filtro del agente).
    FUENTES_OFICIALES    -> páginas que el agente consulta (cada una asociada
                            a una entidad del listado).
    fuentes_por_entidades() -> devuelve solo las fuentes de las entidades
                            elegidas.

Para mejorar los resultados de una entidad, reemplaza su URL base (portada del
sitio) por la página exacta donde publica sus normas (decretos, resoluciones,
circulares...). El agente solo detecta enlaces que nombren un tipo de norma y
lleven un número, por eso conviene apuntar al listado normativo.
"""


# ---------------------------------------------------------------------------
# 1) LISTADO DE ORGANIZACIONES PÚBLICAS (lo que se muestra en el filtro)
# ---------------------------------------------------------------------------

ENTIDADES_PUBLICAS = [
    "Congreso de la República de Colombia",
    "Presidencia de la República",
    "Ministerio del Trabajo",
    "Ministerio de Salud y Protección Social",
    "Ministerio de Ambiente y Desarrollo Sostenible",
    "Ministerio de Minas y Energía",
    "Ministerio de Transporte",
    "Ministerio de Comercio, Industria y Turismo",
    "Ministerio de Hacienda y Crédito Público",
    "Ministerio de Educación Nacional",
    "Ministerio de Agricultura y Desarrollo Rural",
    "Ministerio de Vivienda, Ciudad y Territorio",
    "Ministerio de Tecnologías de la Información y las Comunicaciones",
    "Ministerio de Justicia y del Derecho",
    "Ministerio del Interior",
    "Ministerio de Relaciones Exteriores",
    "Ministerio de Defensa Nacional",
    "Ministerio de Cultura",
    "Ministerio del Deporte",
    "Ministerio de Ciencia, Tecnología e Innovación",
    "Departamento Administrativo de la Función Pública",
    "Departamento Nacional de Planeación",
    "Departamento Administrativo Nacional de Estadística",
    "Departamento Administrativo Nacional de Economía Solidaria",
    "Departamento Administrativo de la Presidencia de la República",
    "Dirección de Impuestos y Aduanas Nacionales",
    "Superintendencia de Industria y Comercio",
    "Superintendencia Financiera de Colombia",
    "Superintendencia de Sociedades",
    "Superintendencia Nacional de Salud",
    "Superintendencia de Servicios Públicos Domiciliarios",
    "Superintendencia de Transporte",
    "Superintendencia de Vigilancia y Seguridad Privada",
    "Superintendencia de Economía Solidaria",
    "Superintendencia de Subsidio Familiar",
    "Superintendencia del Subsidio Familiar",
    "Superintendencia de Notariado y Registro",
    "Superintendencia de Puertos y Transporte",
    "Procuraduría General de la Nación",
    "Contraloría General de la República",
    "Defensoría del Pueblo",
    "Fiscalía General de la Nación",
    "Banco de la República",
    "Unidad de Información y Análisis Financiero",
    "Unidad Nacional para la Gestión del Riesgo de Desastres",
    "Archivo General de la Nación",
    "Instituto Nacional de Vigilancia de Medicamentos y Alimentos",
    "Instituto Nacional de Salud",
    "Instituto Colombiano Agropecuario",
    "Instituto de Hidrología, Meteorología y Estudios Ambientales",
    "Instituto Nacional de Vías",
    "Agencia Nacional de Hidrocarburos",
    "Agencia Nacional de Minería",
    "Agencia Nacional de Infraestructura",
    "Agencia Nacional de Seguridad Vial",
    "Autoridad Nacional de Licencias Ambientales",
    "Servicio Nacional de Aprendizaje",
    "Consejo de Estado",
    "Consejo Nacional Electoral",
    "Registraduría Nacional del Estado Civil",
    "Corporaciones Autónomas Regionales",
    "Comisiones de Regulación",
    "Comisión de Regulación de Energía y Gas",
    "Comisión de Regulación de Agua Potable y Saneamiento Básico",
    "Comisión de Regulación de Comunicaciones",
    "Unidad de Planeación Minero Energética",
    "Agencia Nacional de Contratación Pública – Colombia Compra Eficiente",
    "Instituto Colombiano de Bienestar Familiar",
    "Departamento Administrativo para la Prosperidad Social",
    "Unidad Administrativa Especial de Gestión Pensional y Contribuciones Parafiscales",
    "Unidad Administrativa Especial de Organizaciones Solidarias",
    "Unidad Administrativa Especial de Aeronáutica Civil",
    "Unidad Administrativa Especial de la Justicia Penal Militar y Policial",
    "Unidad Administrativa Especial de Catastro Distrital",
    "Comisión Nacional del Servicio Civil",
    "Consejo Superior de la Judicatura",
    "Consejo Nacional de Política Económica y Social",
]


# ---------------------------------------------------------------------------
# 2) FUENTES ESPECÍFICAS (páginas de normativa ya configuradas)
# ---------------------------------------------------------------------------

_FUENTES_ESPECIFICAS = [

    {
        "nombre": "SUIN-Juriscol",
        "url": "https://www.suin-juriscol.gov.co/suin/",
        "entidad": "Ministerio de Justicia y del Derecho",
        "prioridad": 1,
    },

    {
        "nombre": "Gestor Normativo - Función Pública",
        "url": "https://www.funcionpublica.gov.co/eva/gestornormativo/consulta-tematica.php?texto=todos&todos=1",
        "entidad": "Departamento Administrativo de la Función Pública",
        "prioridad": 1,
    },

    {
        "nombre": "MinSalud - Resoluciones",
        "url": "https://www.minsalud.gov.co/normatividad_nuevo/forms/resoluciones.aspx",
        "entidad": "Ministerio de Salud y Protección Social",
        "prioridad": 1,
    },

    {
        "nombre": "MinSalud - Decretos",
        "url": "https://www.minsalud.gov.co/Normatividad_Nuevo/Forms/Decretos.aspx",
        "entidad": "Ministerio de Salud y Protección Social",
        "prioridad": 1,
    },

    {
        "nombre": "MinAmbiente - Decretos",
        "url": "https://www.minambiente.gov.co/normativa/decretos/",
        "entidad": "Ministerio de Ambiente y Desarrollo Sostenible",
        "prioridad": 1,
    },

    {
        "nombre": "ANLA - Normativa",
        "url": "https://www.anla.gov.co/wanla/eureka/normativa",
        "entidad": "Autoridad Nacional de Licencias Ambientales",
        "prioridad": 1,
    },

    {
        "nombre": "ANLA - Resoluciones",
        "url": "https://www.anla.gov.co/wanla/eureka/normativa/resoluciones",
        "entidad": "Autoridad Nacional de Licencias Ambientales",
        "prioridad": 1,
    },

    {
        "nombre": "ANH - Normatividad",
        "url": "https://www.anh.gov.co/es/normatividad2/normatividad/",
        "entidad": "Agencia Nacional de Hidrocarburos",
        "prioridad": 1,
    },

    {
        "nombre": "Ministerio del Trabajo",
        "url": "https://www.mintrabajo.gov.co/",
        "entidad": "Ministerio del Trabajo",
        "prioridad": 1,
    },
]


# ---------------------------------------------------------------------------
# 3) SITIOS OFICIALES POR ENTIDAD
#    entidad -> lista de (nombre de la fuente, URL)
#    Son portadas de cada entidad: sirven de punto de partida. Si alguna
#    cambia o falla, el agente la reporta como error de esa fuente y sigue
#    con las demás; corrige la URL aquí.
#    Las entidades que ya tienen una fuente específica arriba no se repiten.
#    Las que no aparecen aquí quedan en el filtro marcadas "sin fuente".
# ---------------------------------------------------------------------------

_SITIOS_POR_ENTIDAD = {

    "Congreso de la República de Colombia": [
        ("Secretaría del Senado - Leyes", "https://www.secretariasenado.gov.co/"),
    ],
    "Presidencia de la República": [
        ("Presidencia de la República", "https://www.presidencia.gov.co/"),
    ],
    "Ministerio de Minas y Energía": [
        ("MinEnergía", "https://www.minenergia.gov.co/"),
    ],
    "Ministerio de Transporte": [
        ("MinTransporte", "https://www.mintransporte.gov.co/"),
    ],
    "Ministerio de Comercio, Industria y Turismo": [
        ("MinComercio", "https://www.mincit.gov.co/"),
    ],
    "Ministerio de Hacienda y Crédito Público": [
        ("MinHacienda", "https://www.minhacienda.gov.co/"),
    ],
    "Ministerio de Educación Nacional": [
        ("MinEducación", "https://www.mineducacion.gov.co/"),
    ],
    "Ministerio de Agricultura y Desarrollo Rural": [
        ("MinAgricultura", "https://www.minagricultura.gov.co/"),
    ],
    "Ministerio de Vivienda, Ciudad y Territorio": [
        ("MinVivienda", "https://www.minvivienda.gov.co/"),
    ],
    "Ministerio de Tecnologías de la Información y las Comunicaciones": [
        ("MinTIC", "https://www.mintic.gov.co/"),
    ],
    "Ministerio del Interior": [
        ("MinInterior", "https://www.mininterior.gov.co/"),
    ],
    "Ministerio de Relaciones Exteriores": [
        ("Cancillería", "https://www.cancilleria.gov.co/"),
    ],
    "Ministerio de Defensa Nacional": [
        ("MinDefensa", "https://www.mindefensa.gov.co/"),
    ],
    "Ministerio de Cultura": [
        ("MinCultura", "https://www.mincultura.gov.co/"),
    ],
    "Ministerio del Deporte": [
        ("MinDeporte", "https://www.mindeporte.gov.co/"),
    ],
    "Ministerio de Ciencia, Tecnología e Innovación": [
        ("MinCiencias", "https://minciencias.gov.co/"),
    ],
    "Departamento Nacional de Planeación": [
        ("DNP", "https://www.dnp.gov.co/"),
    ],
    "Departamento Administrativo Nacional de Estadística": [
        ("DANE", "https://www.dane.gov.co/"),
    ],
    "Departamento Administrativo Nacional de Economía Solidaria": [
        ("Organizaciones Solidarias", "https://www.orgsolidarias.gov.co/"),
    ],
    "Departamento Administrativo de la Presidencia de la República": [
        ("Presidencia de la República", "https://www.presidencia.gov.co/"),
    ],
    "Dirección de Impuestos y Aduanas Nacionales": [
        ("DIAN", "https://www.dian.gov.co/"),
    ],
    "Superintendencia de Industria y Comercio": [
        ("SIC", "https://www.sic.gov.co/"),
    ],
    "Superintendencia Financiera de Colombia": [
        ("Superfinanciera", "https://www.superfinanciera.gov.co/"),
    ],
    "Superintendencia de Sociedades": [
        ("Supersociedades", "https://www.supersociedades.gov.co/"),
    ],
    "Superintendencia Nacional de Salud": [
        ("Supersalud", "https://www.supersalud.gov.co/"),
    ],
    "Superintendencia de Servicios Públicos Domiciliarios": [
        ("Superservicios", "https://www.superservicios.gov.co/"),
    ],
    "Superintendencia de Transporte": [
        ("Supertransporte", "https://www.supertransporte.gov.co/"),
    ],
    "Superintendencia de Vigilancia y Seguridad Privada": [
        ("Supervigilancia", "https://www.supervigilancia.gov.co/"),
    ],
    "Superintendencia de Economía Solidaria": [
        ("Supersolidaria", "https://www.supersolidaria.gov.co/"),
    ],
    "Superintendencia de Subsidio Familiar": [
        ("Superintendencia del Subsidio Familiar", "https://www.ssf.gov.co/"),
    ],
    "Superintendencia del Subsidio Familiar": [
        ("Superintendencia del Subsidio Familiar", "https://www.ssf.gov.co/"),
    ],
    "Superintendencia de Notariado y Registro": [
        ("Supernotariado", "https://www.supernotariado.gov.co/"),
    ],
    # Nombre anterior de la Superintendencia de Transporte (mismo sitio).
    "Superintendencia de Puertos y Transporte": [
        ("Supertransporte", "https://www.supertransporte.gov.co/"),
    ],
    "Procuraduría General de la Nación": [
        ("Procuraduría", "https://www.procuraduria.gov.co/"),
    ],
    "Contraloría General de la República": [
        ("Contraloría", "https://www.contraloria.gov.co/"),
    ],
    "Defensoría del Pueblo": [
        ("Defensoría del Pueblo", "https://www.defensoria.gov.co/"),
    ],
    "Fiscalía General de la Nación": [
        ("Fiscalía", "https://www.fiscalia.gov.co/"),
    ],
    "Banco de la República": [
        ("Banco de la República", "https://www.banrep.gov.co/"),
    ],
    "Unidad de Información y Análisis Financiero": [
        ("UIAF", "https://www.uiaf.gov.co/"),
    ],
    "Unidad Nacional para la Gestión del Riesgo de Desastres": [
        ("UNGRD", "https://portal.gestiondelriesgo.gov.co/"),
    ],
    "Archivo General de la Nación": [
        ("AGN", "https://www.archivogeneral.gov.co/"),
    ],
    "Instituto Nacional de Vigilancia de Medicamentos y Alimentos": [
        ("INVIMA", "https://www.invima.gov.co/"),
    ],
    "Instituto Nacional de Salud": [
        ("INS", "https://www.ins.gov.co/"),
    ],
    "Instituto Colombiano Agropecuario": [
        ("ICA", "https://www.ica.gov.co/"),
    ],
    "Instituto de Hidrología, Meteorología y Estudios Ambientales": [
        ("IDEAM", "http://www.ideam.gov.co/"),
    ],
    "Instituto Nacional de Vías": [
        ("INVÍAS", "https://www.invias.gov.co/"),
    ],
    "Agencia Nacional de Minería": [
        ("ANM", "https://www.anm.gov.co/"),
    ],
    "Agencia Nacional de Infraestructura": [
        ("ANI", "https://www.ani.gov.co/"),
    ],
    "Agencia Nacional de Seguridad Vial": [
        ("ANSV", "https://www.ansv.gov.co/"),
    ],
    "Servicio Nacional de Aprendizaje": [
        ("SENA", "https://www.sena.edu.co/"),
    ],
    "Consejo de Estado": [
        ("Consejo de Estado", "https://www.consejodeestado.gov.co/"),
    ],
    "Consejo Nacional Electoral": [
        ("CNE", "https://www.cne.gov.co/"),
    ],
    "Registraduría Nacional del Estado Civil": [
        ("Registraduría", "https://www.registraduria.gov.co/"),
    ],
    # No existe un único sitio: se dejan las corporaciones de las regiones
    # de operación (Huila, Meta, Casanare y Cundinamarca/Bogotá).
    "Corporaciones Autónomas Regionales": [
        ("CAM - Huila", "https://www.cam.gov.co/"),
        ("Cormacarena - Meta", "https://www.cormacarena.gov.co/"),
        ("Corporinoquia - Casanare", "https://www.corporinoquia.gov.co/"),
        ("CAR - Cundinamarca", "https://www.car.gov.co/"),
    ],
    "Comisiones de Regulación": [
        ("CREG", "https://creg.gov.co/"),
        ("CRA", "https://www.cra.gov.co/"),
        ("CRC", "https://www.crcom.gov.co/"),
    ],
    "Comisión de Regulación de Energía y Gas": [
        ("CREG", "https://creg.gov.co/"),
    ],
    "Comisión de Regulación de Agua Potable y Saneamiento Básico": [
        ("CRA", "https://www.cra.gov.co/"),
    ],
    "Comisión de Regulación de Comunicaciones": [
        ("CRC", "https://www.crcom.gov.co/"),
    ],
    "Unidad de Planeación Minero Energética": [
        ("UPME", "https://www.upme.gov.co/"),
    ],
    "Agencia Nacional de Contratación Pública – Colombia Compra Eficiente": [
        ("Colombia Compra Eficiente", "https://www.colombiacompra.gov.co/"),
    ],
    "Instituto Colombiano de Bienestar Familiar": [
        ("ICBF", "https://www.icbf.gov.co/"),
    ],
    "Departamento Administrativo para la Prosperidad Social": [
        ("Prosperidad Social", "https://www.prosperidadsocial.gov.co/"),
    ],
    "Unidad Administrativa Especial de Gestión Pensional y Contribuciones Parafiscales": [
        ("UGPP", "https://www.ugpp.gov.co/"),
    ],
    "Unidad Administrativa Especial de Organizaciones Solidarias": [
        ("Organizaciones Solidarias", "https://www.orgsolidarias.gov.co/"),
    ],
    "Unidad Administrativa Especial de Aeronáutica Civil": [
        ("Aerocivil", "https://www.aerocivil.gov.co/"),
    ],
    "Unidad Administrativa Especial de Catastro Distrital": [
        ("Catastro Bogotá", "https://catastrobogota.gov.co/"),
    ],
    "Comisión Nacional del Servicio Civil": [
        ("CNSC", "https://www.cnsc.gov.co/"),
    ],
    "Consejo Superior de la Judicatura": [
        ("Rama Judicial", "https://www.ramajudicial.gov.co/"),
    ],
    "Consejo Nacional de Política Económica y Social": [
        ("CONPES - DNP", "https://www.dnp.gov.co/CONPES/"),
    ],
    # Sin URL configurada (agrégala cuando la confirmes):
    #   "Unidad Administrativa Especial de la Justicia Penal Militar y Policial"
}


# ---------------------------------------------------------------------------
# 4) LISTA FINAL DE FUENTES (específicas + sitios por entidad)
# ---------------------------------------------------------------------------

def _construir_fuentes():

    fuentes = list(_FUENTES_ESPECIFICAS)

    entidades_con_fuente_especifica = {
        f["entidad"] for f in _FUENTES_ESPECIFICAS
    }

    for entidad in ENTIDADES_PUBLICAS:

        if entidad in entidades_con_fuente_especifica:
            continue

        for nombre, url in _SITIOS_POR_ENTIDAD.get(entidad, []):
            fuentes.append({
                "nombre": nombre,
                "url": url,
                "entidad": entidad,
                "prioridad": 2,
            })

    return fuentes


FUENTES_OFICIALES = _construir_fuentes()


ENTIDADES_CON_FUENTE = {f["entidad"] for f in FUENTES_OFICIALES}

ENTIDADES_SIN_FUENTE = [
    e for e in ENTIDADES_PUBLICAS if e not in ENTIDADES_CON_FUENTE
]


# ---------------------------------------------------------------------------
# 5) FUNCIONES DE CONSULTA
# ---------------------------------------------------------------------------

def _normalizar(texto):
    return " ".join(str(texto or "").split())


def listar_entidades():
    """Listado completo de organizaciones públicas (para el filtro)."""
    return list(ENTIDADES_PUBLICAS)


def tiene_fuente(entidad):
    return _normalizar(entidad) in {
        _normalizar(e) for e in ENTIDADES_CON_FUENTE
    }


def fuentes_por_entidades(entidades=None):
    """
    Devuelve (fuentes, entidades_sin_fuente).

    - entidades=None o vacío: todas las fuentes configuradas.
    - entidades=[...]: solo las fuentes de esas entidades.

    Las fuentes con la misma URL se consultan una sola vez (por ejemplo,
    "Superintendencia de Transporte" y "Superintendencia de Puertos y
    Transporte" comparten sitio).
    """

    if not entidades:
        return list(FUENTES_OFICIALES), []

    elegidas = {_normalizar(e) for e in entidades}

    fuentes = []
    urls_vistas = set()

    for fuente in FUENTES_OFICIALES:

        if _normalizar(fuente["entidad"]) not in elegidas:
            continue

        if fuente["url"] in urls_vistas:
            continue

        urls_vistas.add(fuente["url"])
        fuentes.append(fuente)

    con_fuente = {_normalizar(f["entidad"]) for f in fuentes}

    sin_fuente = [
        e for e in entidades
        if _normalizar(e) not in con_fuente
        and not tiene_fuente(e)
    ]

    return fuentes, sin_fuente
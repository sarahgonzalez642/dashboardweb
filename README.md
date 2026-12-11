# Dashboard Web SG-SST — J&M S.A.S.

Aplicación web para la gestión del Sistema de Gestión de Seguridad y Salud en el Trabajo (SG-SST) de **INGENIERÍA Y SUMINISTROS J&M S.A.S.**, contratista del sector de petróleo y gas en Colombia. Centraliza el control de personal, capacitaciones, inspecciones, plan anual, auditoría y matrices legales, con apoyo de agentes de IA locales.

## Tabla de contenido

1. [Características](#características)
2. [Tecnologías](#tecnologías)
3. [Estructura del proyecto](#estructura-del-proyecto)
4. [Requisitos previos](#requisitos-previos)
5. [Instalación](#instalación)
6. [Configuración](#configuración)
7. [Ejecución](#ejecución)
8. [Módulos](#módulos)
9. [Flujo de ramas](#flujo-de-ramas)
10. [Buenas prácticas y seguridad](#buenas-prácticas-y-seguridad)
11. [Equipo](#equipo)

## Características

- Inicio de sesión con contraseñas cifradas (`bcrypt`) y control de permisos por rol.
- Panel de indicadores con tablas interactivas (AgGrid).
- Gestión de empleados, asistencia y capacitaciones, con generación de materiales (PPTX).
- Inspecciones, plan anual y auditoría con exportación a Excel, Word y PDF.
- Normograma y matrices legales a partir de un Excel unificado.
- Generación de códigos QR y documentos asociados (DOCX/PDF).
- Agente normativo (búsqueda y análisis de normatividad) y agente de riesgos, con modelos locales vía **Ollama**.
- Analizador de documentos y editor integrado.
- Notificaciones por correo electrónico (SMTP).

## Tecnologías

| Capa | Tecnología |
|---|---|
| Interfaz | Streamlit, streamlit-aggrid |
| Datos | PostgreSQL, SQLAlchemy, psycopg2-binary, pandas |
| Documentos | python-docx, docx2pdf, python-pptx, reportlab, openpyxl, qrcode, pillow |
| Seguridad | bcrypt, truststore |
| Web scraping | requests, beautifulsoup4, lxml |
| IA local | Ollama (modelo por defecto `qwen2.5:7b`) |
| Lenguaje | Python 3 |

## Estructura del proyecto

```
dashboard/
├── app.py                  # Punto de entrada de Streamlit
├── iniciar_dashboard.bat   # Arranque rápido en Windows
├── requirements.txt        # Dependencias
├── logo.png
├── .streamlit/
│   ├── config.toml         # Configuración de Streamlit
│   └── secrets.toml        # Credenciales (NO se sube al repositorio)
├── components/             # Vistas de la interfaz (login, dashboard, empleados, QR, etc.)
├── database/               # Conexión y acceso a datos en PostgreSQL
├── agente_legal/           # Agente normativo (Ollama, crawler, fuentes oficiales)
├── utils/                  # Exportadores, generadores, permisos, notificaciones
├── datos/                  # Matrices legales en Excel
├── materiales/             # Material de capacitación (PPTX/PDF)
└── plantillas/             # Plantillas de documentos (DOCX)
```

## Requisitos previos

- Windows 10/11 (también funciona en Linux/macOS, salvo `docx2pdf`, que requiere Microsoft Word).
- Python 3.10 o superior.
- PostgreSQL en ejecución (base de datos `matriz_unica_db`).
- Git.
- [Ollama](https://ollama.com) instalado, solo si usarás los agentes de IA.

## Instalación

```bash
git clone https://github.com/SARAH_USUARIO/dashboardweb.git
cd dashboardweb

python -m venv .venv
.venv\Scripts\activate        # Windows (PowerShell)
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Configuración

### 1. Base de datos

La conexión se define en `database/conexion.py`. Crea la base de datos `matriz_unica_db` en PostgreSQL (puerto 5432) y ajusta el usuario y la contraseña de tu entorno en esa conexión. No publiques credenciales reales en el repositorio.

### 2. Correo electrónico

Copia el archivo de ejemplo y completa tus datos:

```bash
copy .streamlit\secrets.toml.example .streamlit\secrets.toml
```

```toml
[email]
servidor = "smtp.tu-servidor.com"
puerto = 587
usuario = "usuario@tu-dominio.com"
password = "TU_CONTRASEÑA"
remitente = "usuario@tu-dominio.com"
```

`secrets.toml` está en `.gitignore` y **nunca** debe subirse.

### 3. Agentes de IA (opcional)

```bash
ollama pull qwen2.5:7b
```

Variables de entorno opcionales:

| Variable | Valor por defecto | Descripción |
|---|---|---|
| `OLLAMA_URL` | `http://127.0.0.1:11434` | Dirección del servidor Ollama |
| `OLLAMA_MODEL` | `qwen2.5:7b` | Modelo a utilizar |
| `OLLAMA_TIMEOUT_LECTURA` | `600` | Segundos de espera entre fragmentos |
| `OLLAMA_NUM_CTX` | `4096` | Ventana de contexto |
| `OLLAMA_NUM_PREDICT` | `2048` | Máximo de tokens de salida |
| `OLLAMA_KEEP_ALIVE` | `30m` | Tiempo que el modelo permanece en memoria |

## Ejecución

```bash
python -m streamlit run app.py
```

O haz doble clic en `iniciar_dashboard.bat`. La aplicación abre en `http://localhost:8501`.

## Módulos

| Módulo | Descripción |
|---|---|
| Login | Autenticación y control de acceso por rol |
| Dashboard | Indicadores generales del SG-SST |
| Empleados | Gestión de personal |
| Asistencia | Registro de asistencia a actividades |
| Capacitaciones | Programación y materiales de capacitación |
| Inspecciones | Registro y seguimiento de inspecciones |
| Plan anual | Plan anual de trabajo del SG-SST |
| Auditoría | Registro de auditorías y hallazgos |
| Normograma | Matriz de requisitos legales |
| Códigos QR | Generación de QR y documentos asociados |
| Agente normativo | Búsqueda y análisis de normatividad con IA local |
| Agente de riesgos | Apoyo en la identificación y valoración de riesgos |
| Analizador de documentos | Análisis de documentos cargados |
| Editor | Edición de contenido dentro de la aplicación |

## Flujo de ramas

```
database ─┐
back      ─┼─► dev ◄─ dev_sarah / dev_oscar / dev_nelson
front     ─┘     │
                 ▼
                 qa  (pruebas y validación)
                 │
                 ▼
                main (producción)
```

| Rama | Propósito |
|---|---|
| `main` | Versión estable validada |
| `qa` | Pruebas y validación antes de producción |
| `dev` | Integración del desarrollo |
| `dev_sarah`, `dev_oscar`, `dev_nelson` | Ramas personales de cada desarrollador |
| `database`, `back`, `front` | Código por capa: datos, lógica y interfaz |

**Reglas:**

1. Nadie sube directamente a `main` ni a `qa`.
2. Cada persona trabaja en su rama y abre un Pull Request hacia `dev`.
3. `dev` se promueve a `qa`, se valida y solo entonces pasa a `main`.
4. Mensajes de commit con prefijo: `feat`, `fix`, `docs`, `chore`, `test`, `merge`.

## Buenas prácticas y seguridad

- No subir `.venv`, `secrets.toml`, contraseñas ni datos personales de trabajadores.
- Cambiar cualquier credencial que se haya expuesto por error.
- Los archivos de más de 100 MB no se pueden subir a GitHub.
- Los datos de empleados están sujetos a la Ley 1581 de 2012 (protección de datos personales).

## Equipo

| Responsable | Rama |
|---|---|
| Sarah Gonzalez | `dev_sarah` |
| Oscar | `dev_oscar` |
| Nelson Gutierrez | `dev_nelson` |

---

© INGENIERÍA Y SUMINISTROS J&M S.A.S.

@echo off
REM Inicia el dashboard con recarga automática al guardar cambios.
REM Colócalo en la misma carpeta que app.py y haz doble clic.
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m streamlit run app.py
) else (
    python -m streamlit run app.py
)

pause
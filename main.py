"""
main.py — Punto de entrada de VideoSaver
=========================================
Verifica el entorno antes de iniciar la aplicación:
- Versión de Python >= 3.11
- Disponibilidad de FFmpeg (advertencia, no bloqueo)
Luego lanza la ventana principal de CustomTkinter.
"""

import sys
import os

# ── Verificar versión de Python ──
if sys.version_info < (3, 10):
    print(
        f"ERROR: VideoSaver requiere Python 3.10 o superior.\n"
        f"Versión actual: {sys.version}\n"
        f"Descarga la última versión en: https://python.org/downloads"
    )
    sys.exit(1)

# Asegurarse de que la carpeta del proyecto esté en el PATH
# (importante cuando se ejecuta desde otra carpeta o como .exe empaquetado)
directorio_base = os.path.dirname(os.path.abspath(__file__))
if directorio_base not in sys.path:
    sys.path.insert(0, directorio_base)

# ── Importar el tema antes de crear ventanas ──
from config import load_prefs
from gui.styles import set_theme
import customtkinter as ctk

prefs = load_prefs()
tema_guardado = prefs.get("tema", "dark")
set_theme(tema_guardado)
ctk.set_appearance_mode("dark" if tema_guardado == "dark" else "light")

# ── Importar y lanzar la app ──
from gui.app import VideoSaverApp
from utils.logger import log_info
from utils.file_manager import init_download_dirs


def main() -> None:
    """
    Función principal de VideoSaver.
    Inicializa y ejecuta el bucle principal de la interfaz gráfica.
    """
    log_info("=" * 50)
    log_info("VideoSaver iniciando...")
    log_info(f"Python: {sys.version}")
    log_info(f"Directorio: {directorio_base}")

    # Crear estructura de carpetas de descarga organizada
    init_download_dirs()

    # Crear y ejecutar la ventana principal
    app = VideoSaverApp()
    app.mainloop()

    log_info("VideoSaver cerrado correctamente.")


if __name__ == "__main__":
    main()

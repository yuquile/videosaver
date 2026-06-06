"""
utils/logger.py — Sistema de logging de VideoSaver
====================================================
Registra eventos, errores y advertencias en un archivo .log
con timestamp y nivel de severidad.
"""

import logging
import sys
from pathlib import Path
from datetime import datetime

# Importamos la ruta del log desde config
# (importamos de forma segura por si config tiene algún problema)
try:
    from config import LOG_FILE
except ImportError:
    LOG_FILE = Path(__file__).parent.parent / "videosaver.log"


def _setup_logger() -> logging.Logger:
    """
    Configura y retorna el logger principal de la aplicación.
    Escribe en archivo y también muestra en consola durante desarrollo.
    """
    logger = logging.getLogger("VideoSaver")
    logger.setLevel(logging.DEBUG)

    # Evitar duplicar handlers si se llama varias veces
    if logger.handlers:
        return logger

    # Formato: [2024-01-15 10:30:45] INFO — Mensaje aquí
    fmt = logging.Formatter(
        fmt="[%(asctime)s] %(levelname)s — %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # Handler para archivo (guarda TODO, incluyendo DEBUG)
    try:
        file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(fmt)
        logger.addHandler(file_handler)
    except (IOError, OSError) as e:
        # Si no puede crear el archivo, continúa solo con consola
        print(f"[Logger] No se pudo crear archivo de log: {e}", file=sys.stderr)

    # Handler para consola (DEBUG en desarrollo, WARNING en .exe empaquetado)
    # sys.frozen es True cuando PyInstaller empaqueta la app como .exe
    nivel_consola = logging.DEBUG if not getattr(sys, "frozen", False) else logging.WARNING
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(nivel_consola)
    console_handler.setFormatter(fmt)
    logger.addHandler(console_handler)

    return logger


# Instancia global del logger (se importa desde otros módulos)
logger = _setup_logger()


def log_info(mensaje: str) -> None:
    """Registra un mensaje informativo."""
    logger.info(mensaje)


def log_warning(mensaje: str) -> None:
    """Registra una advertencia."""
    logger.warning(mensaje)


def log_error(mensaje: str, exc_info: bool = False) -> None:
    """
    Registra un error.
    
    Args:
        mensaje: Descripción del error
        exc_info: Si True, incluye el traceback completo en el log
    """
    logger.error(mensaje, exc_info=exc_info)


def log_debug(mensaje: str) -> None:
    """Registra información de depuración (solo visible en modo debug)."""
    logger.debug(mensaje)

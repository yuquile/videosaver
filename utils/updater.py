"""
utils/updater.py — Actualización de yt-dlp desde la app
=========================================================
Permite verificar y actualizar yt-dlp sin salir de VideoSaver.
Se usa cuando TikTok cambia su API y la versión instalada queda obsoleta.
"""

import subprocess
import sys
from typing import Optional

from utils.logger import log_info, log_error


def check_ytdlp_update() -> Optional[str]:
    """
    Obtiene la versión actual de yt-dlp instalada en el sistema.

    Retorna:
        str: Versión instalada (ej: '2026.3.17'), o None si falla.
    """
    try:
        resultado = subprocess.run(
            [sys.executable, "-m", "yt_dlp", "--version"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if resultado.returncode == 0:
            version = resultado.stdout.strip()
            log_info(f"Versión actual de yt-dlp: {version}")
            return version
    except Exception as e:
        log_error(f"No se pudo verificar la versión de yt-dlp: {e}")

    return None


def update_ytdlp() -> bool:
    """
    Actualiza yt-dlp a la última versión disponible en PyPI via pip.
    Se ejecuta en un subproceso para no bloquear la GUI.

    Retorna:
        True si la actualización fue exitosa, False si falló.
    """
    log_info("Iniciando actualización de yt-dlp...")

    try:
        resultado = subprocess.run(
            [sys.executable, "-m", "pip", "install", "-U", "yt-dlp"],
            capture_output=True,
            text=True,
            timeout=120,  # Máximo 2 minutos para la descarga
        )

        if resultado.returncode == 0:
            log_info(f"yt-dlp actualizado correctamente.\n{resultado.stdout.strip()}")
            return True
        else:
            log_error(
                f"Error al actualizar yt-dlp (código {resultado.returncode}):\n"
                f"{resultado.stderr.strip()}"
            )
            return False

    except subprocess.TimeoutExpired:
        log_error("Tiempo de espera agotado al actualizar yt-dlp (>2 min).")
        return False
    except Exception as e:
        log_error(f"Excepción al actualizar yt-dlp: {e}")
        return False

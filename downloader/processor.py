"""
downloader/processor.py — Verificación y configuración de FFmpeg
=================================================================
Detecta si FFmpeg está instalado en el sistema y expone su ruta
para que yt-dlp lo use en conversiones de audio y postprocesamiento.
"""

import shutil
import subprocess
from pathlib import Path
from typing import Optional

from config import FFMPEG_SEARCH_PATHS
from utils.logger import log_info, log_warning, log_error


# Variable global que cachea la ruta de FFmpeg tras la primera búsqueda
_ffmpeg_path_cache: Optional[str] = None


def get_ffmpeg_path() -> Optional[str]:
    """
    Busca FFmpeg en el sistema y retorna su ruta completa.
    La búsqueda se hace solo una vez y el resultado se cachea.

    Busca en este orden:
    1. PATH del sistema (instalación estándar con 'ffmpeg' en PATH)
    2. Rutas comunes de instalación manual en Windows (C:/ffmpeg/bin/, etc.)
    3. Carpeta local al proyecto (si se distribuye junto al .exe)

    Retorna:
        str: Ruta completa al ejecutable ffmpeg.exe, o None si no se encontró.
    """
    global _ffmpeg_path_cache

    # Retornar el resultado cacheado si ya se buscó antes
    if _ffmpeg_path_cache is not None:
        return _ffmpeg_path_cache

    for ruta in FFMPEG_SEARCH_PATHS:
        # shutil.which busca en el PATH del sistema
        if ruta == "ffmpeg":
            resultado = shutil.which("ffmpeg")
            if resultado:
                log_info(f"FFmpeg encontrado en PATH: {resultado}")
                _ffmpeg_path_cache = resultado
                return _ffmpeg_path_cache

        # Para rutas específicas, verificar si el archivo existe
        else:
            path_obj = Path(ruta)
            if path_obj.exists() and path_obj.is_file():
                log_info(f"FFmpeg encontrado en: {ruta}")
                _ffmpeg_path_cache = ruta
                return _ffmpeg_path_cache

    log_warning("FFmpeg no encontrado en ninguna ruta conocida.")
    return None


def check_ffmpeg() -> bool:
    """
    Verifica si FFmpeg está disponible y funcional en el sistema.

    Retorna:
        True si FFmpeg está instalado y responde correctamente.
        False si no se encontró o no funciona.
    """
    ruta = get_ffmpeg_path()

    if ruta is None:
        return False

    # Intentar ejecutar 'ffmpeg -version' para confirmar que funciona
    try:
        resultado = subprocess.run(
            [ruta, "-version"],
            capture_output=True,
            text=True,
            timeout=10
        )
        funciona = resultado.returncode == 0

        if funciona:
            # Extraer versión de la primera línea del output
            primera_linea = resultado.stdout.split("\n")[0]
            log_info(f"FFmpeg verificado: {primera_linea}")
        else:
            log_warning(f"FFmpeg encontrado pero no funciona correctamente. "
                        f"Código de salida: {resultado.returncode}")

        return funciona

    except (subprocess.TimeoutExpired, FileNotFoundError, OSError) as e:
        log_error(f"Error al verificar FFmpeg: {e}")
        return False


def get_ffmpeg_version() -> Optional[str]:
    """
    Obtiene la versión de FFmpeg instalada.

    Retorna:
        String con la versión (ej: 'ffmpeg version 6.1.1') o None si no está disponible.
    """
    ruta = get_ffmpeg_path()
    if ruta is None:
        return None

    try:
        resultado = subprocess.run(
            [ruta, "-version"],
            capture_output=True,
            text=True,
            timeout=10
        )
        if resultado.returncode == 0:
            return resultado.stdout.split("\n")[0]
    except Exception as e:
        log_error(f"Error al obtener versión de FFmpeg: {e}")

    return None


def build_ydl_ffmpeg_opts() -> dict:
    """
    Genera las opciones de FFmpeg para pasar a yt-dlp (YoutubeDL).
    Si FFmpeg no está en PATH pero sí en una ruta alternativa,
    configura yt-dlp para usar esa ruta.

    Retorna:
        dict con la clave 'ffmpeg_location' si aplica, o dict vacío
        si FFmpeg está en PATH (yt-dlp lo encuentra automáticamente).
    """
    ruta = get_ffmpeg_path()

    if ruta is None:
        return {}  # yt-dlp intentará encontrarlo por su cuenta

    # Si la ruta es solo 'ffmpeg', está en el PATH y yt-dlp lo usa automáticamente
    if ruta == "ffmpeg":
        return {}

    # Si es una ruta absoluta, extraer solo la carpeta (yt-dlp espera el directorio)
    carpeta_ffmpeg = str(Path(ruta).parent)
    log_info(f"Configurando yt-dlp con ffmpeg_location: {carpeta_ffmpeg}")
    return {"ffmpeg_location": carpeta_ffmpeg}

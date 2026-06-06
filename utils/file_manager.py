"""
utils/file_manager.py — Manejo de archivos y historial
========================================================
Gestiona rutas, nombres de archivo, verificación de espacio en disco
y la persistencia del historial de descargas en JSON.
"""

import json
import os
import re
import shutil
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional

from config import HISTORY_FILE, HISTORY_MAX_ENTRIES, REQUIRED_DIRS
from utils.logger import log_info, log_warning, log_error

# Lock para proteger el acceso concurrente al historial (ej: lote con múltiples descargas)
_history_lock = threading.Lock()


# ─────────────────────────────────────────────────────────────
#  Funciones de historial (persistencia en data/history.json)
# ─────────────────────────────────────────────────────────────

def load_history() -> list[dict]:
    """
    Lee el historial de descargas desde data/history.json.

    Retorna:
        Lista de entradas del historial. Cada entrada es un dict con:
        - title (str): Título del video
        - platform (str): 'youtube' o 'tiktok'
        - quality (str): Calidad o formato descargado (ej: '720p', 'MP3')
        - filepath (str): Ruta absoluta del archivo descargado
        - date (str): Fecha en formato ISO 8601
        Retorna lista vacía si el archivo no existe o está corrupto.
    """
    try:
        if HISTORY_FILE.exists():
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                datos = json.load(f)
                log_info(f"Historial cargado: {len(datos)} entradas.")
                return datos
    except json.JSONDecodeError as e:
        log_error(f"Historial corrupto, se reiniciará: {e}")
    except IOError as e:
        log_error(f"No se pudo leer el historial: {e}")

    return []


def save_to_history(entry: dict) -> None:
    """
    Agrega una nueva entrada al historial y guarda en disco.
    Mantiene un máximo de HISTORY_MAX_ENTRIES entradas (elimina las más antiguas).
    Thread-safe: usa _history_lock para evitar condiciones de carrera en modo lote.

    Args:
        entry (dict): Entrada a guardar. Debe tener:
            - title (str): Título del video
            - platform (str): 'youtube' o 'tiktok'
            - quality (str): Calidad o formato (ej: '720p', 'MP3')
            - filepath (str): Ruta absoluta del archivo
            - date (str): Fecha ISO (se genera automáticamente si no se provee)
    """
    with _history_lock:
        # Asegurarse de que tenga fecha
        if "date" not in entry:
            entry["date"] = datetime.now().isoformat()

        # Crear carpeta data/ si no existe
        HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)

        # Cargar historial actual y agregar la nueva entrada al principio
        history = load_history()
        history.insert(0, entry)

        # Mantener solo las últimas N entradas
        history = history[:HISTORY_MAX_ENTRIES]

        try:
            with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                json.dump(history, f, ensure_ascii=False, indent=2)
            log_info(f"Historial actualizado: '{entry.get('title', 'sin título')}'")
        except IOError as e:
            log_error(f"No se pudo guardar el historial: {e}")


def clear_history() -> None:
    """
    Borra completamente el historial de descargas.
    Útil para el botón 'Limpiar historial' en la GUI.
    """
    try:
        if HISTORY_FILE.exists():
            HISTORY_FILE.unlink()
            log_info("Historial limpiado.")
    except IOError as e:
        log_error(f"No se pudo limpiar el historial: {e}")


# ─────────────────────────────────────────────────────────────
#  Inicialización de carpetas de descarga
# ─────────────────────────────────────────────────────────────

def init_download_dirs() -> None:
    """
    Crea todas las carpetas de descarga de VideoSaver si no existen.
    Se llama una vez al arrancar la aplicación desde main.py.

    Estructura creada en Downloads del usuario:
        VideoSaver/
            youtube/        ← descargas individuales de YouTube
            tiktok/         ← descargas individuales de TikTok
            lote/
                youtube/    ← descargas en lote de YouTube
                tiktok/     ← descargas en lote de TikTok
    """
    for directory in REQUIRED_DIRS:
        try:
            directory.mkdir(parents=True, exist_ok=True)
            log_info(f"Carpeta verificada: {directory}")
        except Exception as e:
            log_error(f"No se pudo crear carpeta {directory}: {e}")


# ─────────────────────────────────────────────────────────────
#  Funciones de nombres y rutas de archivo
# ─────────────────────────────────────────────────────────────

def sanitize_filename(nombre: str, max_length: int = 100) -> str:
    """
    Limpia un nombre de archivo eliminando caracteres inválidos en Windows.

    Args:
        nombre: Nombre original (generalmente el título del video)
        max_length: Longitud máxima del nombre (sin extensión)

    Retorna:
        Nombre limpio y seguro para usar como nombre de archivo en Windows.
    """
    # Caracteres no permitidos en Windows: \ / : * ? " < > |
    nombre_limpio = re.sub(r'[\\/:*?"<>|]', "_", nombre)

    # Eliminar espacios múltiples y al inicio/final
    nombre_limpio = re.sub(r"\s+", " ", nombre_limpio).strip()

    # Truncar si es muy largo (Windows tiene límite de 260 chars en la ruta total)
    if len(nombre_limpio) > max_length:
        nombre_limpio = nombre_limpio[:max_length].rstrip()

    # Si quedó vacío, usar nombre genérico
    if not nombre_limpio:
        nombre_limpio = "video_sin_titulo"

    return nombre_limpio


def ensure_unique_path(filepath: Path) -> Path:
    """
    Si el archivo ya existe, agrega un número al final para que sea único.
    Ejemplo: video.mp4 → video (1).mp4 → video (2).mp4

    Args:
        filepath: Ruta del archivo deseada

    Retorna:
        Ruta única que no existe en disco.
    """
    if not filepath.exists():
        return filepath

    stem = filepath.stem
    suffix = filepath.suffix
    parent = filepath.parent
    contador = 1

    while True:
        nueva_ruta = parent / f"{stem} ({contador}){suffix}"
        if not nueva_ruta.exists():
            return nueva_ruta
        contador += 1


def get_download_path(output_dir: str, titulo: str, extension: str) -> Path:
    """
    Genera la ruta completa para guardar un archivo descargado.
    Sanitiza el nombre y garantiza que no haya conflictos.

    Args:
        output_dir: Carpeta destino de descarga
        titulo: Título del video (se usará como nombre de archivo)
        extension: Extensión sin punto (ej: 'mp4', 'mp3')

    Retorna:
        Path completo y único para el archivo.
    """
    nombre_limpio = sanitize_filename(titulo)
    ruta_base = Path(output_dir) / f"{nombre_limpio}.{extension}"
    return ensure_unique_path(ruta_base)


# ─────────────────────────────────────────────────────────────
#  Verificación de espacio en disco
# ─────────────────────────────────────────────────────────────

def check_disk_space(output_dir: str, required_bytes: int) -> bool:
    """
    Verifica si hay suficiente espacio en disco para una descarga.

    Args:
        output_dir: Carpeta destino donde se guardará el archivo
        required_bytes: Espacio necesario en bytes

    Retorna:
        True si hay suficiente espacio, False si no.
    """
    try:
        # shutil.disk_usage retorna (total, used, free)
        espacio_libre = shutil.disk_usage(output_dir).free

        # Agregar un 10% de margen de seguridad
        espacio_requerido = int(required_bytes * 1.1)

        tiene_espacio = espacio_libre >= espacio_requerido

        if not tiene_espacio:
            libre_mb = espacio_libre / (1024 * 1024)
            requerido_mb = espacio_requerido / (1024 * 1024)
            log_warning(
                f"Espacio insuficiente: {libre_mb:.1f} MB libres, "
                f"{requerido_mb:.1f} MB requeridos."
            )

        return tiene_espacio

    except (FileNotFoundError, PermissionError) as e:
        log_error(f"No se pudo verificar el espacio en disco: {e}")
        return True  # Asumir que hay espacio si no se puede verificar


def format_file_size(bytes_size: Optional[int]) -> str:
    """
    Convierte bytes a una representación legible (KB, MB, GB).

    Args:
        bytes_size: Tamaño en bytes (puede ser None si es desconocido)

    Retorna:
        String formateado como '4.7 MB' o 'Desconocido'.
    """
    if bytes_size is None or bytes_size <= 0:
        return "Desconocido"

    for unidad in ["B", "KB", "MB", "GB"]:
        if bytes_size < 1024:
            return f"{bytes_size:.1f} {unidad}"
        bytes_size /= 1024

    return f"{bytes_size:.1f} TB"


def open_folder(path: str) -> None:
    """
    Abre una carpeta en el explorador de Windows usando os.startfile(),
    que es la API nativa de Windows y no expone a inyección de comandos
    a diferencia de subprocess.Popen con strings interpoladas.

    Args:
        path: Ruta de la carpeta a abrir
    """
    try:
        os.startfile(path)  # Seguro: no pasa por shell, API nativa de Windows
        log_info(f"Carpeta abierta: {path}")
    except Exception as e:
        log_error(f"No se pudo abrir la carpeta: {e}")

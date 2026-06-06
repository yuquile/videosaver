"""
downloader/youtube.py — Descarga de videos de YouTube
======================================================
Usa yt-dlp para obtener información de videos y descargarlos.
Soporta descarga de video (con selección de calidad) y solo audio MP3.
"""

import threading
from pathlib import Path
from typing import Callable, Optional

import yt_dlp

from config import DEFAULT_DOWNLOAD_DIR
from downloader.processor import build_ydl_ffmpeg_opts
from utils.file_manager import sanitize_filename, check_disk_space
from utils.logger import log_info, log_warning, log_error


# ─────────────────────────────────────────────────────────────
#  Obtener información del video
# ─────────────────────────────────────────────────────────────

def get_video_info(url: str) -> dict:
    """
    Obtiene metadatos e información de formatos disponibles de un video de YouTube.

    Args:
        url (str): URL del video o playlist de YouTube

    Retorna:
        dict con:
            - title (str): Título del video
            - thumbnail_url (str): URL de la miniatura en alta resolución
            - duration (int): Duración en segundos
            - duration_str (str): Duración formateada (ej: "3:45")
            - uploader (str): Nombre del canal
            - view_count (int): Número de vistas
            - available_formats (list): Lista de formatos descargables
                Cada formato es un dict con:
                - format_id (str): ID interno de yt-dlp
                - ext (str): Extensión del archivo (mp4, webm, etc.)
                - height (int|None): Altura del video en píxeles (None para audio)
                - filesize (int|None): Tamaño estimado en bytes
                - vcodec (str): Codec de video
                - acodec (str): Codec de audio
                - label (str): Etiqueta legible (ej: "1080p MP4")
            - is_playlist (bool): True si es una playlist
            - playlist_count (int): Cantidad de videos (solo para playlists)

    Lanza:
        ValueError: Si el video es privado o no está disponible
        ConnectionError: Si no hay conexión a internet
        Exception: Para otros errores de yt-dlp
    """
    log_info(f"Obteniendo info de YouTube: {url[:80]}")

    # Opciones de yt-dlp para solo extraer info (sin descargar)
    ydl_opts = {
        "quiet": True,              # No imprimir en consola
        "no_warnings": True,
        "extract_flat": False,      # Extraer info completa
        "skip_download": True,      # Solo información, no descargar
        "noplaylist": True,         # Ignorar lista aunque la URL tenga list=
        "playlist_items": "1",      # Si pasa el filtro anterior, solo primer ítem
        **build_ydl_ffmpeg_opts(),  # Agregar ruta de FFmpeg si aplica
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

    except yt_dlp.utils.DownloadError as e:
        error_msg = str(e).lower()
        if "private" in error_msg or "unavailable" in error_msg:
            raise ValueError("Este video no está disponible o es privado.")
        if "sign in" in error_msg or "age" in error_msg:
            raise ValueError("Este video requiere inicio de sesión o verificación de edad.")
        if "network" in error_msg or "connection" in error_msg:
            raise ConnectionError("Sin conexión. Verifica tu red e intenta de nuevo.")
        raise Exception(f"Error al obtener información: {e}")

    # ── Procesar formatos disponibles ──
    formatos_raw = info.get("formats", [])
    available_formats = _procesar_formatos(formatos_raw)

    # ── Formatear duración ──
    duracion_seg = info.get("duration", 0) or 0
    duracion_str = _segundos_a_tiempo(duracion_seg)

    # ── Detectar si es playlist ──
    es_playlist = info.get("_type") == "playlist"
    playlist_count = info.get("playlist_count", 0) if es_playlist else 0

    resultado = {
        "title": info.get("title", "Sin título"),
        "thumbnail_url": info.get("thumbnail", ""),
        "duration": duracion_seg,
        "duration_str": duracion_str,
        "uploader": info.get("uploader", "Desconocido"),
        "view_count": info.get("view_count", 0),
        "available_formats": available_formats,
        "is_playlist": es_playlist,
        "playlist_count": playlist_count,
    }

    log_info(f"Info obtenida: '{resultado['title']}' — {len(available_formats)} formatos")
    return resultado


def _procesar_formatos(formatos_raw: list) -> list[dict]:
    """
    Filtra y ordena los formatos disponibles para mostrar al usuario.
    Solo incluye formatos con video (no solo audio) y sin DRM.

    Args:
        formatos_raw: Lista de formatos crudos de yt-dlp

    Retorna:
        Lista de formatos procesados, ordenados de mayor a menor calidad.
    """
    formatos_vistos = set()  # Para evitar duplicados de calidad
    formatos_procesados = []

    for fmt in formatos_raw:
        # Saltar formatos sin video o con DRM
        if fmt.get("vcodec") in (None, "none"):
            continue
        if fmt.get("has_drm"):
            continue

        altura = fmt.get("height")
        if not altura:
            continue

        ext = fmt.get("ext", "mp4")
        clave = (altura, ext)

        # Evitar duplicados
        if clave in formatos_vistos:
            continue
        formatos_vistos.add(clave)

        # Tamaño del archivo (puede ser None si yt-dlp no puede estimarlo)
        filesize = fmt.get("filesize") or fmt.get("filesize_approx")

        formatos_procesados.append({
            "format_id": fmt.get("format_id", ""),
            "ext": ext,
            "height": altura,
            "filesize": filesize,
            "vcodec": fmt.get("vcodec", ""),
            "acodec": fmt.get("acodec", ""),
            "label": f"{altura}p {ext.upper()}",
        })

    # Ordenar de mayor a menor calidad (altura)
    formatos_procesados.sort(key=lambda f: f["height"], reverse=True)
    return formatos_procesados


# ─────────────────────────────────────────────────────────────
#  Descargar video
# ─────────────────────────────────────────────────────────────

def download_video(
    url: str,
    format_id: str,
    output_dir: str,
    progress_hook: Callable[[dict], None],
    cancel_event: Optional[threading.Event] = None,
    options: Optional[dict] = None,
) -> str:
    """
    Descarga un video de YouTube en el formato/calidad indicado.

    Args:
        url (str): URL del video de YouTube
        format_id (str): ID del formato (de get_video_info().available_formats)
                         o una calidad como '720', '1080', 'best'
        output_dir (str): Carpeta donde guardar el video
        progress_hook (callable): Función llamada en cada actualización de progreso.
            Recibe un dict con: status, downloaded_bytes, total_bytes, speed, eta, filename
        cancel_event (threading.Event, opcional): Evento para cancelar la descarga.
            Si se activa, la descarga se detiene limpiamente.
        options (dict, opcional): Opciones adicionales (no usadas actualmente, para compatibilidad con DownloadQueue)

    Retorna:
        str: Ruta absoluta del archivo descargado.

    Lanza:
        Exception: Si la descarga falla o se cancela.
    """
    log_info(f"Iniciando descarga YouTube: format_id='{format_id}', dir='{output_dir}'")

    # Ruta de descarga (yt-dlp determina el nombre final)
    output_template = str(Path(output_dir) / "%(title)s.%(ext)s")

    # Selector de formato: combinar video + el mejor audio disponible
    # El '+bestaudio' hace que yt-dlp mezcle el video con el mejor audio
    if format_id in ("best", "bestvideo"):
        formato_seleccionado = "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"
    else:
        # Formato específico + mejor audio disponible
        formato_seleccionado = f"{format_id}+bestaudio[ext=m4a]/bestvideo[height<={format_id}][ext=mp4]+bestaudio[ext=m4a]/best[height<={format_id}]"

    # Variable para capturar la ruta del archivo descargado
    archivo_descargado = {"path": None}

    def hook_interno(d: dict) -> None:
        """Hook interno que intercepta el progreso y verifica cancelación."""
        # Verificar si el usuario canceló
        if cancel_event and cancel_event.is_set():
            raise yt_dlp.utils.DownloadError("Descarga cancelada por el usuario")

        # Capturar la ruta cuando la descarga termina
        if d.get("status") == "finished":
            archivo_descargado["path"] = d.get("filename")

        # Llamar al hook externo de la GUI
        if progress_hook:
            progress_hook(d)

    ydl_opts = {
        "format": formato_seleccionado,
        "outtmpl": output_template,
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [hook_interno],
        "noplaylist": True,         # Descargar solo el video, nunca la playlist completa
        # Merge automático de video+audio con FFmpeg
        "merge_output_format": "mp4",
        **build_ydl_ffmpeg_opts(),
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)

            # Si la ruta no fue capturada por el hook, intentar extraerla del info
            if not archivo_descargado["path"] and info:
                nombre = sanitize_filename(info.get("title", "video"))
                ext = info.get("ext", "mp4")
                archivo_descargado["path"] = str(Path(output_dir) / f"{nombre}.{ext}")

    except yt_dlp.utils.DownloadError as e:
        error_msg = str(e)
        if "cancelada" in error_msg.lower() or "cancelled" in error_msg.lower():
            raise Exception("Descarga cancelada por el usuario")
        raise Exception(f"Error al descargar: {error_msg}")

    ruta_final = archivo_descargado["path"] or output_dir
    log_info(f"Descarga completada: {ruta_final}")
    return ruta_final


# ─────────────────────────────────────────────────────────────
#  Descargar solo audio (MP3)
# ─────────────────────────────────────────────────────────────

def download_audio_mp3(
    url: str,
    output_dir: str,
    progress_hook: Callable[[dict], None],
    cancel_event: Optional[threading.Event] = None,
    options: Optional[dict] = None,
) -> str:
    """
    Extrae solo el audio de un video de YouTube y lo guarda como MP3.
    Incluye metadatos (título, artista, miniatura) usando FFmpeg.

    Args:
        url (str): URL del video de YouTube
        output_dir (str): Carpeta donde guardar el MP3
        progress_hook (callable): Función de progreso (misma firma que download_video)
        cancel_event (threading.Event, opcional): Evento de cancelación
        options (dict, opcional): Para compatibilidad con DownloadQueue

    Retorna:
        str: Ruta absoluta del archivo MP3 descargado.
    """
    log_info(f"Iniciando extracción de audio MP3: {url[:80]}")

    output_template = str(Path(output_dir) / "%(title)s.%(ext)s")
    archivo_descargado = {"path": None}

    def hook_interno(d: dict) -> None:
        if cancel_event and cancel_event.is_set():
            raise yt_dlp.utils.DownloadError("Descarga cancelada por el usuario")
        if d.get("status") == "finished":
            # La ruta tendrá extensión .mp3 después de la conversión
            archivo_descargado["path"] = d.get("filename", "").replace(".webm", ".mp3").replace(".m4a", ".mp3")
        if progress_hook:
            progress_hook(d)

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": output_template,
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [hook_interno],
        # Postprocesador: convierte a MP3 con calidad 192kbps
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            },
            {
                # Agrega metadatos al MP3 (título, artista, etc.)
                "key": "FFmpegMetadata",
                "add_metadata": True,
            },
            {
                # Incrusta la miniatura como carátula del MP3
                "key": "EmbedThumbnail",
                "already_have_thumbnail": False,
            },
        ],
        "writethumbnail": True,  # Necesario para EmbedThumbnail
        **build_ydl_ffmpeg_opts(),
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)

            if not archivo_descargado["path"] and info:
                nombre = sanitize_filename(info.get("title", "audio"))
                archivo_descargado["path"] = str(Path(output_dir) / f"{nombre}.mp3")

    except yt_dlp.utils.DownloadError as e:
        error_msg = str(e)
        if "cancelada" in error_msg.lower():
            raise Exception("Descarga cancelada por el usuario")
        raise Exception(f"Error al extraer audio: {error_msg}")

    ruta_final = archivo_descargado["path"] or output_dir
    log_info(f"Audio MP3 completado: {ruta_final}")
    return ruta_final


# ─────────────────────────────────────────────────────────────
#  Descargar playlist de YouTube
# ─────────────────────────────────────────────────────────────

def get_playlist_info(url: str) -> dict:
    """
    Obtiene información básica de una playlist de YouTube.

    Args:
        url (str): URL de la playlist (youtube.com/playlist?list=...)

    Retorna:
        dict con:
            - title (str): Nombre de la playlist
            - count (int): Número de videos
            - uploader (str): Nombre del canal
            - thumbnail_url (str): Miniatura de la playlist
    """
    log_info(f"Obteniendo info de playlist: {url[:80]}")

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,   # Solo lista de videos, sin info detallada de cada uno
        "skip_download": True,
        **build_ydl_ffmpeg_opts(),
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

        return {
            "title": info.get("title", "Playlist sin título"),
            "count": len(info.get("entries", [])),
            "uploader": info.get("uploader", "Desconocido"),
            "thumbnail_url": info.get("thumbnail", ""),
        }

    except Exception as e:
        raise Exception(f"Error al obtener información de la playlist: {e}")


# ─────────────────────────────────────────────────────────────
#  Funciones auxiliares
# ─────────────────────────────────────────────────────────────

def _segundos_a_tiempo(segundos: int) -> str:
    """
    Convierte segundos a formato mm:ss o hh:mm:ss.

    Args:
        segundos: Duración en segundos

    Retorna:
        String formateado (ej: '3:45' o '1:23:45')
    """
    if not segundos or segundos <= 0:
        return "0:00"

    horas = segundos // 3600
    minutos = (segundos % 3600) // 60
    segs = segundos % 60

    if horas > 0:
        return f"{horas}:{minutos:02d}:{segs:02d}"
    return f"{minutos}:{segs:02d}"

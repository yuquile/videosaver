"""
downloader/tiktok.py — Descarga de videos de TikTok
=====================================================
Usa yt-dlp con configuración específica para TikTok.
Soporta descarga sin marca de agua (con cadena de fallbacks),
descarga con marca de agua y extracción de solo audio MP3.
"""

import threading
from pathlib import Path
from typing import Callable, Optional

import yt_dlp

from config import TIKTOK_NO_WATERMARK_FORMATS
from downloader.processor import build_ydl_ffmpeg_opts
from utils.file_manager import sanitize_filename
from utils.logger import log_info, log_warning, log_error


# ─────────────────────────────────────────────────────────────
#  Headers HTTP requeridos por TikTok para evitar bloqueos
# ─────────────────────────────────────────────────────────────

# TikTok rechaza solicitudes sin un User-Agent de navegador real.
# Estos headers simulan Chrome en Windows, que TikTok acepta.
TIKTOK_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.tiktok.com/",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
}

# Forzar descarga vía página web en lugar de API directa.
# Reduce errores "Unexpected response from webpage request".
TIKTOK_EXTRACTOR_ARGS = {
    "tiktok": {"webpage_download": ["1"]}
}


# ─────────────────────────────────────────────────────────────
#  Obtener información del video
# ─────────────────────────────────────────────────────────────

def get_video_info(url: str) -> dict:
    """
    Obtiene metadatos de un video de TikTok.

    Args:
        url (str): URL del video de TikTok

    Retorna:
        dict con:
            - title (str): Descripción/título del video
            - thumbnail_url (str): URL de la miniatura
            - duration (int): Duración en segundos
            - duration_str (str): Duración formateada (ej: "0:15")
            - author (str): Nombre del creador (@usuario)
            - like_count (int): Número de likes
            - view_count (int): Número de vistas

    Lanza:
        ValueError: Si el video es privado o fue eliminado
        ConnectionError: Si no hay conexión a internet
        Exception: Para otros errores
    """
    log_info(f"Obteniendo info de TikTok: {url[:80]}")

    # Estrategia 1: usar webpage_download (más estable, evita bloqueos de API)
    # Estrategia 2: sin webpage_download (por si la primera falla)
    estrategias = [
        {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "http_headers": TIKTOK_HEADERS,
            "extractor_args": TIKTOK_EXTRACTOR_ARGS,   # Con webpage_download
            **build_ydl_ffmpeg_opts(),
        },
        {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "http_headers": TIKTOK_HEADERS,
            # Sin extractor_args: usa la API directa de TikTok
            **build_ydl_ffmpeg_opts(),
        },
    ]

    ultimo_error = None
    info = None

    for i, ydl_opts in enumerate(estrategias):
        try:
            log_info(f"TikTok get_info: estrategia {i+1}/{len(estrategias)}")
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
            break  # Éxito, salir del bucle

        except yt_dlp.utils.DownloadError as e:
            error_msg = str(e)
            error_lower = error_msg.lower()

            # Errores definitivos: no tiene sentido reintentar
            if "private" in error_lower or "unavailable" in error_lower or "removed" in error_lower:
                raise ValueError("Este video de TikTok no está disponible o fue eliminado.")
            if "network" in error_lower or "connection" in error_lower:
                raise ConnectionError("Sin conexión. Verifica tu red e intenta de nuevo.")

            log_warning(f"TikTok get_info estrategia {i+1} falló: {error_msg[:120]}")
            ultimo_error = e
            continue  # Intentar la siguiente estrategia

    if info is None:
        raise Exception(f"Error al obtener información de TikTok: {ultimo_error}")

    # Duración en segundos
    duracion_seg = info.get("duration", 0) or 0
    duracion_str = _segundos_a_tiempo(duracion_seg)

    resultado = {
        "title": info.get("title") or info.get("description", "Video de TikTok"),
        "thumbnail_url": info.get("thumbnail", ""),
        "duration": duracion_seg,
        "duration_str": duracion_str,
        "author": info.get("uploader") or info.get("creator", "@usuario"),
        "like_count": info.get("like_count", 0) or 0,
        "view_count": info.get("view_count", 0) or 0,
    }

    log_info(f"Info TikTok obtenida: '{resultado['title'][:60]}' de {resultado['author']}")
    return resultado


# ─────────────────────────────────────────────────────────────
#  Descargar video de TikTok
# ─────────────────────────────────────────────────────────────

def download_video(
    url: str,
    output_dir: str,
    progress_hook: Callable[[dict], None],
    watermark: bool = False,
    cancel_event: Optional[threading.Event] = None,
    status_callback: Optional[Callable[[str], None]] = None,
    options: Optional[dict] = None,
) -> dict:
    """
    Descarga un video de TikTok con soporte de eliminación de marca de agua.

    Si watermark=False, intenta una cadena de formatos sin marca de agua.
    Si ninguno funciona, descarga con marca de agua y notifica al usuario.

    Args:
        url (str): URL del video de TikTok
        output_dir (str): Carpeta donde guardar el video
        progress_hook (callable): Función de progreso (misma firma que YouTube)
        watermark (bool): Si True, descarga la versión estándar (con WM).
                          Si False, intenta descargar sin marca de agua.
        cancel_event (threading.Event, opcional): Evento de cancelación
        status_callback (callable, opcional): Función para notificar estado a la GUI.
            Se llama con un string de mensaje (ej: advertencia de WM).
        options (dict, opcional): Para compatibilidad con DownloadQueue.
            Puede contener: watermark, audio_only

    Retorna:
        dict con:
            - filepath (str): Ruta absoluta del archivo descargado
            - had_watermark_fallback (bool): True si no se pudo evitar la marca de agua
            - format_used (str): Formato que se usó finalmente

    Lanza:
        Exception: Si todos los formatos fallan o la descarga es cancelada
    """
    # Si se pasan options (desde DownloadQueue), extraer watermark de ahí
    if options:
        watermark = options.get("watermark", watermark)
        audio_only = options.get("audio_only", False)
        if audio_only:
            ruta = download_audio_mp3(url, output_dir, progress_hook, cancel_event)
            return {"filepath": ruta, "had_watermark_fallback": False, "format_used": "mp3"}

    log_info(f"Iniciando descarga TikTok — sin_WM={not watermark}: {url[:80]}")

    output_template = str(Path(output_dir) / "%(uploader)s_%(title)s.%(ext)s")
    archivo_descargado = {"path": None}

    def hook_interno(d: dict) -> None:
        """Hook que intercepta progreso y verifica cancelación."""
        if cancel_event and cancel_event.is_set():
            raise yt_dlp.utils.DownloadError("Descarga cancelada por el usuario")
        if d.get("status") == "finished":
            archivo_descargado["path"] = d.get("filename")
        if progress_hook:
            progress_hook(d)

    # ── Seleccionar formatos a intentar ──
    if watermark:
        # El usuario quiere la versión con marca de agua (más confiable)
        formatos_a_intentar = ["best[vcodec!=none]", "best"]
    else:
        # Cadena de fallbacks sin marca de agua
        formatos_a_intentar = TIKTOK_NO_WATERMARK_FORMATS

    ultimo_error = None
    had_watermark_fallback = False

    for i, formato in enumerate(formatos_a_intentar):
        # Si fue cancelado, salir
        if cancel_event and cancel_event.is_set():
            raise Exception("Descarga cancelada por el usuario")

        log_info(f"TikTok: intentando formato [{i+1}/{len(formatos_a_intentar)}]: '{formato}'")

        # Limpiar la ruta capturada del intento anterior
        archivo_descargado["path"] = None

        ydl_opts = {
            "format": formato,
            "outtmpl": output_template,
            "quiet": True,
            "no_warnings": True,
            "progress_hooks": [hook_interno],
            # Headers y extractor necesarios para TikTok
            "http_headers": TIKTOK_HEADERS,
            "extractor_args": TIKTOK_EXTRACTOR_ARGS,
            **build_ydl_ffmpeg_opts(),
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)

                # Capturar ruta si el hook no la obtuvo
                if not archivo_descargado["path"] and info:
                    nombre = sanitize_filename(
                        info.get("title") or info.get("uploader", "tiktok_video")
                    )
                    ext = info.get("ext", "mp4")
                    archivo_descargado["path"] = str(Path(output_dir) / f"{nombre}.{ext}")

            # ── Descarga exitosa ──
            # Verificar si usamos un formato de fallback con posible WM
            formatos_sin_wm_garantizado = ["download_addr-0", "play_addr-0"]
            had_watermark_fallback = formato not in formatos_sin_wm_garantizado and not watermark

            if had_watermark_fallback and status_callback:
                msg = (
                    f"⚠️ No se pudo descargar sin marca de agua (formato '{formato}'). "
                    "Se descargó la versión estándar."
                )
                log_warning(msg)
                status_callback(msg)

            ruta_final = archivo_descargado["path"] or output_dir
            log_info(f"TikTok descargado exitosamente: {ruta_final}")

            return {
                "filepath": ruta_final,
                "had_watermark_fallback": had_watermark_fallback,
                "format_used": formato,
            }

        except yt_dlp.utils.DownloadError as e:
            error_msg = str(e)
            if "cancelada" in error_msg.lower() or "cancelled" in error_msg.lower():
                raise Exception("Descarga cancelada por el usuario")

            log_warning(f"Formato '{formato}' falló: {error_msg[:100]}")
            ultimo_error = e
            continue  # Intentar el siguiente formato

    # ── Todos los formatos fallaron ──
    raise Exception(
        f"No se pudo descargar el video de TikTok. "
        f"Último error: {ultimo_error}"
    )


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
    Descarga solo el audio de un video de TikTok y lo convierte a MP3.

    Args:
        url (str): URL del video de TikTok
        output_dir (str): Carpeta donde guardar el MP3
        progress_hook (callable): Función de progreso
        cancel_event (threading.Event, opcional): Evento de cancelación
        options (dict, opcional): Para compatibilidad con DownloadQueue

    Retorna:
        str: Ruta absoluta del archivo MP3.
    """
    log_info(f"Extrayendo audio MP3 de TikTok: {url[:80]}")

    output_template = str(Path(output_dir) / "%(uploader)s_%(title)s.%(ext)s")
    archivo_descargado = {"path": None}

    def hook_interno(d: dict) -> None:
        if cancel_event and cancel_event.is_set():
            raise yt_dlp.utils.DownloadError("Cancelado")
        if d.get("status") == "finished":
            nombre = d.get("filename", "")
            # Ajustar extensión a .mp3
            for ext_vieja in [".webm", ".m4a", ".mp4", ".aac"]:
                nombre = nombre.replace(ext_vieja, ".mp3")
            archivo_descargado["path"] = nombre
        if progress_hook:
            progress_hook(d)

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": output_template,
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [hook_interno],
        # Headers y extractor necesarios para TikTok
        "http_headers": TIKTOK_HEADERS,
        "extractor_args": TIKTOK_EXTRACTOR_ARGS,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            },
            {
                "key": "FFmpegMetadata",
                "add_metadata": True,
            },
        ],
        **build_ydl_ffmpeg_opts(),
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)

            if not archivo_descargado["path"] and info:
                nombre = sanitize_filename(
                    info.get("title") or info.get("uploader", "audio_tiktok")
                )
                archivo_descargado["path"] = str(Path(output_dir) / f"{nombre}.mp3")

    except yt_dlp.utils.DownloadError as e:
        if "cancelad" in str(e).lower():
            raise Exception("Descarga cancelada por el usuario")
        raise Exception(f"Error al extraer audio de TikTok: {e}")

    ruta_final = archivo_descargado["path"] or output_dir
    log_info(f"Audio TikTok MP3 completado: {ruta_final}")
    return ruta_final


# ─────────────────────────────────────────────────────────────
#  Función auxiliar
# ─────────────────────────────────────────────────────────────

def _segundos_a_tiempo(segundos: int) -> str:
    """Convierte segundos a formato mm:ss."""
    if not segundos or segundos <= 0:
        return "0:00"
    minutos = segundos // 60
    segs = segundos % 60
    return f"{minutos}:{segs:02d}"

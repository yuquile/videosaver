"""
downloader/detector.py — Detector de plataforma de video
=========================================================
Analiza una URL y determina si pertenece a YouTube o TikTok.
Es el primer paso antes de descargar cualquier video.
"""

import re
from urllib.parse import urlparse

from utils.logger import log_info, log_debug


# ─────────────────────────────────────────────────────────────
#  Patrones de URL reconocidos
# ─────────────────────────────────────────────────────────────

# Patrones de YouTube (videos individuales, Shorts y playlists)
YOUTUBE_PATTERNS = [
    r"youtube\.com/watch",           # Video estándar: youtube.com/watch?v=...
    r"youtu\.be/",                   # URL corta: youtu.be/ID
    r"youtube\.com/shorts/",         # YouTube Shorts
    r"youtube\.com/playlist\?list=", # Playlist completa
    r"youtube\.com/live/",           # Stream en vivo
    r"music\.youtube\.com/watch",   # YouTube Music
]

# Patrones de TikTok (videos individuales)
TIKTOK_PATTERNS = [
    r"tiktok\.com/@.+/video/",      # URL completa: tiktok.com/@usuario/video/ID
    r"vm\.tiktok\.com/",            # URL corta: vm.tiktok.com/CODIGO
    r"www\.tiktok\.com/t/",         # Otra URL corta de TikTok
    r"tiktok\.com/t/",              # Sin www
]


def detect_platform(url: str) -> str:
    """
    Analiza una URL y retorna la plataforma a la que pertenece.

    Args:
        url (str): URL completa del video (puede tener o no 'https://')

    Retorna:
        str: 'youtube' si es un video/playlist de YouTube,
             'tiktok' si es un video de TikTok.

    Lanza:
        ValueError: Si la URL está vacía, mal formada, o no pertenece
                    a ninguna plataforma soportada.
    """
    # Validar que no esté vacía
    if not url or not url.strip():
        raise ValueError("La URL no puede estar vacía.")

    url = url.strip()

    # Agregar https:// si no tiene esquema (para que urlparse funcione bien)
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    # Verificar estructura básica de URL
    parsed = urlparse(url)
    if not parsed.netloc:
        raise ValueError(f"La URL no tiene un dominio válido: '{url}'")

    url_lower = url.lower()

    # ── Verificar YouTube ──
    for patron in YOUTUBE_PATTERNS:
        if re.search(patron, url_lower):
            log_info(f"Plataforma detectada: YouTube — {url[:60]}")
            return "youtube"

    # ── Verificar TikTok ──
    for patron in TIKTOK_PATTERNS:
        if re.search(patron, url_lower):
            log_info(f"Plataforma detectada: TikTok — {url[:60]}")
            return "tiktok"

    # ── No reconocida ──
    dominio = parsed.netloc
    raise ValueError(
        f"La URL '{dominio}' no es de YouTube ni TikTok. "
        "Solo se soportan URLs de youtube.com, youtu.be y tiktok.com."
    )


def is_youtube_playlist(url: str) -> bool:
    """
    Verifica si una URL de YouTube es una playlist completa.

    Args:
        url (str): URL de YouTube

    Retorna:
        True si es una playlist (tiene 'list=' en la URL), False si es un video individual.
    """
    url_lower = url.lower()
    # Una playlist tiene 'playlist?list=' o puede ser un video con '&list='
    # Solo consideramos playlist "pura" cuando NO tiene 'watch?v=' o tiene 'playlist?list='
    es_playlist_pura = "playlist?list=" in url_lower
    log_debug(f"¿Es playlist?: {es_playlist_pura} — {url[:60]}")
    return es_playlist_pura


def normalize_url(url: str) -> str:
    """
    Normaliza una URL agregando https:// si le falta el esquema.

    Args:
        url (str): URL posiblemente sin esquema

    Retorna:
        URL con esquema https:// garantizado.
    """
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        return "https://" + url
    return url

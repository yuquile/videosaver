"""
config.py — Configuración global de VideoSaver
================================================
Centraliza rutas, constantes de diseño y configuración de FFmpeg.
Cualquier valor que necesites cambiar a nivel global, cámbialo aquí.
"""

import os
import sys
import json
from pathlib import Path

PREFS_FILE = Path.home() / "Downloads" / "VideoSaver" / "prefs.json"

def save_pref(key: str, value: str) -> None:
    prefs = load_prefs()
    prefs[key] = value
    PREFS_FILE.parent.mkdir(parents=True, exist_ok=True)
    PREFS_FILE.write_text(json.dumps(prefs, indent=2))

def load_prefs() -> dict:
    if PREFS_FILE.exists():
        try:
            return json.loads(PREFS_FILE.read_text())
        except Exception:
            return {}
    return {}

# ─────────────────────────────────────────────
#  Información de la aplicación
# ─────────────────────────────────────────────
APP_NAME = "VideoSaver"
APP_VERSION = "1.0.0"
APP_AUTHOR = "VideoSaver Team"

# ─────────────────────────────────────────────
#  Rutas base del proyecto
# ─────────────────────────────────────────────
# Carpeta raíz del proyecto (donde está este archivo)
BASE_DIR = Path(__file__).parent.resolve()

# Carpeta de assets (íconos, imágenes de la app)
ASSETS_DIR = BASE_DIR / "assets"

# Carpeta de datos persistentes (historial JSON)
DATA_DIR = BASE_DIR / "data"

# Archivo de historial de descargas
HISTORY_FILE = DATA_DIR / "history.json"

# Archivo de log de eventos
LOG_FILE = BASE_DIR / "videosaver.log"

# ─────────────────────────────────────────────
#  Carpetas de descarga organizadas por plataforma y modo
# ─────────────────────────────────────────────
# Raíz de VideoSaver dentro de Downloads del usuario
DOWNLOADS_BASE = Path.home() / "Downloads" / "VideoSaver"

# Subcarpetas por modo Individual
DIR_YOUTUBE      = DOWNLOADS_BASE / "youtube"
DIR_TIKTOK       = DOWNLOADS_BASE / "tiktok"

# Subcarpetas por modo Lote
DIR_LOTE_YOUTUBE = DOWNLOADS_BASE / "lote" / "youtube"
DIR_LOTE_TIKTOK  = DOWNLOADS_BASE / "lote" / "tiktok"

# Lista completa de carpetas que deben existir al arrancar
REQUIRED_DIRS = [
    DIR_YOUTUBE,
    DIR_TIKTOK,
    DIR_LOTE_YOUTUBE,
    DIR_LOTE_TIKTOK,
]

# Compatibilidad con código existente que usa DEFAULT_DOWNLOAD_DIR
DEFAULT_DOWNLOAD_DIR = DOWNLOADS_BASE

# ─────────────────────────────────────────────
#  Configuración de FFmpeg
# ─────────────────────────────────────────────
# Rutas donde buscar FFmpeg (en orden de prioridad)
FFMPEG_SEARCH_PATHS = [
    # 1. FFmpeg en el PATH del sistema (instalación estándar)
    "ffmpeg",
    # 2. Ruta común de instalación manual en Windows
    r"C:\ffmpeg\bin\ffmpeg.exe",
    r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
    r"C:\Program Files (x86)\ffmpeg\bin\ffmpeg.exe",
    # 3. Carpeta local al proyecto (por si lo distribuyen junto a la app)
    str(BASE_DIR / "ffmpeg" / "bin" / "ffmpeg.exe"),
]

# ─────────────────────────────────────────────
#  Configuración de la interfaz gráfica
# ─────────────────────────────────────────────
# Dimensiones de la ventana principal (ancho x alto), no redimensionable
WINDOW_WIDTH = 660
WINDOW_HEIGHT = 800

# Tema de CustomTkinter: "dark", "light" o "system"
APP_THEME = "dark"

# Colores principales (dark mode)
COLOR_BG_PRIMARY = "#0F172A"        # Fondo principal (azul pizarra muy oscuro)
COLOR_BG_SECONDARY = "#1E293B"      # Fondo de paneles/secciones
COLOR_BG_TERTIARY = "#334155"       # Fondo de inputs, cards
COLOR_ACCENT = "#2563EB"            # Azul principal de acento
COLOR_ACCENT_HOVER = "#1D4ED8"      # Azul más oscuro para hover
COLOR_ACCENT_SUCCESS = "#10B981"    # Verde para éxito
COLOR_ACCENT_WARNING = "#F59E0B"    # Amarillo para advertencias
COLOR_ACCENT_ERROR = "#EF4444"      # Rojo para errores
COLOR_TEXT_PRIMARY = "#F1F5F9"      # Texto principal (casi blanco)
COLOR_TEXT_SECONDARY = "#94A3B8"    # Texto secundario (gris azulado)
COLOR_BORDER = "#334155"            # Color de bordes

# Fuente principal de la app
FONT_FAMILY = "Segoe UI"
FONT_SIZE_SMALL = 11
FONT_SIZE_NORMAL = 13
FONT_SIZE_LARGE = 15
FONT_SIZE_TITLE = 18

# Tamaño del thumbnail preview en la GUI
THUMBNAIL_WIDTH = 160
THUMBNAIL_HEIGHT = 90

# ─────────────────────────────────────────────
#  Configuración de descargas
# ─────────────────────────────────────────────
# Máximo de entradas en el historial
HISTORY_MAX_ENTRIES = 50

# Tiempo de espera (segundos) para peticiones de red
NETWORK_TIMEOUT = 30

# Cadena de formatos TikTok sin marca de agua (orden de prioridad)
TIKTOK_NO_WATERMARK_FORMATS = [
    "download_addr-0",          # API directa TikTok (mejor calidad, sin WM)
    "play_addr-0",              # Alternativa directa
    "h264_540p_randomvideo",    # Formato legacy sin WM
    "best[vcodec!=none]",       # Mejor disponible con video (puede tener WM)
]

# Calidades de video que se mostrarán en el selector (YouTube)
YOUTUBE_QUALITY_LABELS = {
    "2160": "4K (2160p)",
    "1440": "1440p",
    "1080": "1080p Full HD",
    "720": "720p HD",
    "480": "480p",
    "360": "360p",
    "240": "240p",
    "144": "144p",
}

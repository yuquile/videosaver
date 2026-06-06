"""
gui/styles.py — Sistema de estilos y colores de VideoSaver
===========================================================
Centraliza todos los colores, fuentes y configuraciones de apariencia.
Importa estas constantes en los componentes para mantener coherencia visual.
"""

import customtkinter as ctk
from config import (
    APP_THEME,
    COLOR_ACCENT,
    COLOR_BG_PRIMARY,
    COLOR_BG_SECONDARY,
    COLOR_BG_TERTIARY,
    COLOR_ACCENT_HOVER,
    COLOR_ACCENT_SUCCESS,
    COLOR_ACCENT_WARNING,
    COLOR_ACCENT_ERROR,
    COLOR_TEXT_PRIMARY,
    COLOR_TEXT_SECONDARY,
    COLOR_BORDER,
    FONT_FAMILY,
    FONT_SIZE_SMALL,
    FONT_SIZE_NORMAL,
    FONT_SIZE_LARGE,
    FONT_SIZE_TITLE,
)


THEMES = {
    "dark": {
        "name": "dark",
        "bg_root":        "#0d1117",
        "bg_frame":       "#161b22",
        "bg_card":        "#1c2333",
        "bg_input":       "#21262d",
        "bg_hover":       "#30363d",
        "accent_primary": "#2f81f7",
        "accent_hover":   "#1f6feb",
        "accent_danger":  "#da3633",
        "accent_danger_hover": "#b91c1c",
        "accent_warning": "#e67e22",
        "accent_warning_hover": "#ca6f1e",
        "accent_success": "#3fb950",
        "text_primary":   "#e6edf3",
        "text_secondary": "#8b949e",
        "text_muted":     "#484f58",
        "border":         "#30363d",
        "progress_bg":    "#21262d",
        "progress_fill":  "#2f81f7",
        "ctk_mode":       "dark",
    },
    "light": {
        "name": "light",
        "bg_root":        "#f0f4f8",
        "bg_frame":       "#ffffff",
        "bg_card":        "#f6f8fa",
        "bg_input":       "#ffffff",
        "bg_hover":       "#e8ecf0",
        "accent_primary": "#0969da",
        "accent_hover":   "#0550ae",
        "accent_danger":  "#cf222e",
        "accent_danger_hover": "#a40e26",
        "accent_warning": "#e67e22",
        "accent_warning_hover": "#ca6f1e",
        "accent_success": "#1a7f37",
        "text_primary":   "#1f2328",
        "text_secondary": "#656d76",
        "text_muted":     "#a1a7ae",
        "border":         "#d0d7de",
        "progress_bg":    "#d0d7de",
        "progress_fill":  "#0969da",
        "ctk_mode":       "light",
    }
}

CURRENT_THEME = THEMES["dark"]

def get_theme() -> dict:
    return CURRENT_THEME

def set_theme(name: str) -> None:
    global CURRENT_THEME
    CURRENT_THEME = THEMES[name]

# Mantenemos estas constantes para compatibilidad con código no migrado aún
BG_PRIMARY = COLOR_BG_PRIMARY       
BG_SECONDARY = COLOR_BG_SECONDARY   
BG_TERTIARY = COLOR_BG_TERTIARY     

ACCENT = COLOR_ACCENT               
ACCENT_HOVER = COLOR_ACCENT_HOVER   
SUCCESS = COLOR_ACCENT_SUCCESS      
WARNING = COLOR_ACCENT_WARNING      
ERROR = COLOR_ACCENT_ERROR          

TEXT_PRIMARY = COLOR_TEXT_PRIMARY   
TEXT_SECONDARY = COLOR_TEXT_SECONDARY 
BORDER = COLOR_BORDER               


# ─────────────────────────────────────────────────────────────
#  Fuentes tipográficas
# ─────────────────────────────────────────────────────────────

def font(size: int = FONT_SIZE_NORMAL, weight: str = "normal") -> ctk.CTkFont:
    """
    Crea una fuente CTkFont con la familia Segoe UI.

    Args:
        size: Tamaño en puntos (por defecto: 13)
        weight: 'normal' o 'bold'

    Retorna:
        CTkFont lista para usar en widgets.
    """
    return ctk.CTkFont(family=FONT_FAMILY, size=size, weight=weight)


# Fuentes predefinidas para uso rápido
FONT_SMALL = None       # Se inicializan en apply_theme() para evitar
FONT_NORMAL = None      # errores de "no display" antes de crear la ventana
FONT_LARGE = None
FONT_TITLE = None
FONT_BOLD = None
FONT_SMALL_BOLD = None


def init_fonts() -> None:
    """
    Inicializa las fuentes globales. Llamar DESPUÉS de crear la ventana CTk.
    """
    global FONT_SMALL, FONT_NORMAL, FONT_LARGE, FONT_TITLE, FONT_BOLD, FONT_SMALL_BOLD

    FONT_SMALL = ctk.CTkFont(family=FONT_FAMILY, size=FONT_SIZE_SMALL)
    FONT_NORMAL = ctk.CTkFont(family=FONT_FAMILY, size=FONT_SIZE_NORMAL)
    FONT_LARGE = ctk.CTkFont(family=FONT_FAMILY, size=FONT_SIZE_LARGE)
    FONT_TITLE = ctk.CTkFont(family=FONT_FAMILY, size=FONT_SIZE_TITLE, weight="bold")
    FONT_BOLD = ctk.CTkFont(family=FONT_FAMILY, size=FONT_SIZE_NORMAL, weight="bold")
    FONT_SMALL_BOLD = ctk.CTkFont(family=FONT_FAMILY, size=FONT_SIZE_SMALL, weight="bold")


# ─────────────────────────────────────────────────────────────
#  Estilos de widgets (kwargs comunes para CTk widgets)
# ─────────────────────────────────────────────────────────────

# Estilo de frame tipo "card" (panel con fondo secundario)
CARD_FRAME_KWARGS = {
    "fg_color": BG_SECONDARY,
    "corner_radius": 12,
}

# Estilo de botón principal (azul acento)
BUTTON_PRIMARY_KWARGS = {
    "fg_color": ACCENT,
    "hover_color": ACCENT_HOVER,
    "text_color": TEXT_PRIMARY,
    "corner_radius": 8,
    "border_width": 0,
}

# Estilo de botón secundario (transparente con borde)
BUTTON_SECONDARY_KWARGS = {
    "fg_color": BG_TERTIARY,
    "hover_color": BORDER,
    "text_color": TEXT_PRIMARY,
    "corner_radius": 8,
    "border_width": 1,
    "border_color": BORDER,
}

# Estilo de botón de éxito (verde)
BUTTON_SUCCESS_KWARGS = {
    "fg_color": SUCCESS,
    "hover_color": "#0D9968",
    "text_color": TEXT_PRIMARY,
    "corner_radius": 8,
}

# Estilo de botón de error/cancelar (rojo)
BUTTON_DANGER_KWARGS = {
    "fg_color": ERROR,
    "hover_color": "#DC2626",
    "text_color": TEXT_PRIMARY,
    "corner_radius": 8,
}

# Estilo de campo de texto (Entry)
ENTRY_KWARGS = {
    "fg_color": BG_TERTIARY,
    "border_color": BORDER,
    "text_color": TEXT_PRIMARY,
    "placeholder_text_color": TEXT_SECONDARY,
    "corner_radius": 8,
    "border_width": 1,
}

# Estilo de label de sección/título
LABEL_SECTION_KWARGS = {
    "text_color": TEXT_SECONDARY,
}

# Estilo de label de texto principal
LABEL_PRIMARY_KWARGS = {
    "text_color": TEXT_PRIMARY,
}

# ─────────────────────────────────────────────────────────────
#  Colores de estado para la barra de progreso
# ─────────────────────────────────────────────────────────────

STATUS_COLORS = {
    "idle":        TEXT_SECONDARY,   # Gris — sin actividad
    "loading":     ACCENT,           # Azul — cargando información
    "downloading": ACCENT,           # Azul — descargando
    "done":        SUCCESS,          # Verde — completado
    "error":       ERROR,            # Rojo — error
    "warning":     WARNING,          # Amarillo — advertencia
    "cancelled":   WARNING,          # Amarillo — cancelado
}

# Colores de la barra de progreso según estado
PROGRESS_COLORS = {
    "idle":        BG_TERTIARY,
    "downloading": ACCENT,
    "done":        SUCCESS,
    "error":       ERROR,
}

# ─────────────────────────────────────────────────────────────
#  Íconos de texto (emoji) para plataformas y estados
# ─────────────────────────────────────────────────────────────

ICON_YOUTUBE = "▶"
ICON_TIKTOK = "♪"
ICON_SUCCESS = "✓"
ICON_ERROR = "✕"
ICON_WARNING = "⚠"
ICON_DOWNLOAD = "↓"
ICON_FOLDER = "📁"
ICON_HISTORY = "🕐"
ICON_PASTE = "📋"
ICON_CANCEL = "⏹"

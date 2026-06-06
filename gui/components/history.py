"""
gui/components/history.py — Historial de descargas recientes
=============================================================
Muestra las últimas descargas realizadas en una lista scrollable.
Carga el historial desde el archivo JSON al iniciar.
"""

import customtkinter as ctk
from datetime import datetime
from typing import Callable, Optional
from pathlib import Path

from gui import styles
from utils.file_manager import load_history, clear_history
from utils.file_manager import open_folder
from utils.logger import log_debug


class HistoryComponent(ctk.CTkFrame):
    """
    Componente de historial de descargas con:
    - Lista scrollable de las últimas 10 descargas visibles
    - Cada entrada muestra: plataforma, título, calidad y fecha
    - Clic en una entrada para abrir la carpeta del archivo
    - Botón para limpiar el historial
    """

    def __init__(self, parent, **kwargs):
        super().__init__(parent, **styles.CARD_FRAME_KWARGS, **kwargs)

        self._entradas: list[dict] = []
        self._on_open_file: Optional[Callable] = None

        self._build_ui()
        self._cargar_historial()

    def _build_ui(self) -> None:
        """Construye la interfaz del historial."""

        # ── Encabezado ──
        encabezado = ctk.CTkFrame(self, fg_color="transparent")
        encabezado.pack(fill="x", padx=16, pady=(12, 0))

        ctk.CTkLabel(
            encabezado,
            text=f"{styles.ICON_HISTORY}  HISTORIAL DE DESCARGAS",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL, weight="bold"),
            anchor="w",
        ).pack(side="left")

        # Botón limpiar historial
        self._btn_limpiar = ctk.CTkButton(
            encabezado,
            text="Limpiar",
            width=70,
            height=26,
            command=self._limpiar_historial,
            fg_color="transparent",
            hover_color=styles.BG_TERTIARY,
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
            border_width=1,
            border_color=styles.BORDER,
            corner_radius=6,
        )
        self._btn_limpiar.pack(side="right")

        # ── Separador ──
        ctk.CTkFrame(
            self,
            height=1,
            fg_color=styles.BORDER,
        ).pack(fill="x", padx=16, pady=(8, 0))

        # ── Lista scrollable ──
        self._frame_lista = ctk.CTkScrollableFrame(
            self,
            fg_color="transparent",
            scrollbar_button_color=styles.BG_TERTIARY,
            scrollbar_button_hover_color=styles.BORDER,
            height=140,
        )
        self._frame_lista.pack(fill="both", expand=True, padx=8, pady=8)

        # Label que se muestra cuando no hay historial
        self._label_vacio = ctk.CTkLabel(
            self._frame_lista,
            text="No hay descargas recientes",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
        )

    # ─────────────────────────────────────────────────────────
    #  API pública
    # ─────────────────────────────────────────────────────────

    def add_entry(self, entry: dict) -> None:
        """
        Agrega una nueva entrada al historial (al principio de la lista).
        Se llama desde app.py después de cada descarga exitosa.

        Args:
            entry (dict): Debe tener: title, platform, quality, filepath, date
        """
        self._entradas.insert(0, entry)
        self._rebuild_list()
        log_debug(f"Historial actualizado: '{entry.get('title', '')[:40]}'")

    def refresh(self) -> None:
        """Recarga el historial desde el archivo JSON."""
        self._cargar_historial()

    # ─────────────────────────────────────────────────────────
    #  Métodos internos
    # ─────────────────────────────────────────────────────────

    def _cargar_historial(self) -> None:
        """Carga las entradas desde el archivo JSON y reconstruye la lista."""
        self._entradas = load_history()
        self._rebuild_list()

    def _rebuild_list(self) -> None:
        """Limpia y reconstruye todos los items de la lista."""
        # Limpiar items anteriores
        for widget in self._frame_lista.winfo_children():
            widget.destroy()

        if not self._entradas:
            # Mostrar mensaje de lista vacía
            self._label_vacio = ctk.CTkLabel(
                self._frame_lista,
                text="No hay descargas recientes",
                text_color=styles.TEXT_SECONDARY,
                font=styles.font(styles.FONT_SIZE_SMALL),
            )
            self._label_vacio.pack(pady=20)
            return

        # Mostrar solo las últimas 20 en la lista visible
        for entrada in self._entradas[:20]:
            self._crear_item(entrada)

    def _crear_item(self, entry: dict) -> None:
        """
        Crea un item visual para una entrada del historial.

        Args:
            entry: Diccionario con los datos de la descarga
        """
        # Frame del item (con hover)
        frame_item = ctk.CTkFrame(
            self._frame_lista,
            fg_color="transparent",
            corner_radius=6,
        )
        frame_item.pack(fill="x", pady=2)

        # Fila con toda la info
        fila = ctk.CTkFrame(frame_item, fg_color="transparent")
        fila.pack(fill="x", padx=8, pady=4)

        # ── Ícono de plataforma ──
        plataforma = entry.get("platform", "")
        icono = styles.ICON_YOUTUBE if plataforma == "youtube" else styles.ICON_TIKTOK
        color_icono = "#FF0000" if plataforma == "youtube" else "#69C9D0"

        ctk.CTkLabel(
            fila,
            text=icono,
            text_color=color_icono,
            font=styles.font(styles.FONT_SIZE_NORMAL),
            width=20,
        ).pack(side="left", padx=(0, 8))

        # ── Título (truncado) ──
        titulo = entry.get("title", "Sin título")
        if len(titulo) > 35:
            titulo = titulo[:35] + "..."

        lbl_titulo = ctk.CTkLabel(
            fila,
            text=titulo,
            text_color=styles.TEXT_PRIMARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
            anchor="w",
        )
        lbl_titulo.pack(side="left", fill="x", expand=True)

        # ── Calidad ──
        ctk.CTkLabel(
            fila,
            text=entry.get("quality", ""),
            text_color=styles.ACCENT,
            font=styles.font(styles.FONT_SIZE_SMALL, weight="bold"),
            width=60,
            anchor="e",
        ).pack(side="right", padx=(8, 0))

        # ── Fecha ──
        fecha_texto = _formatear_fecha(entry.get("date", ""))
        ctk.CTkLabel(
            fila,
            text=fecha_texto,
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL - 1),
            width=40,
            anchor="e",
        ).pack(side="right")

        # ── Separador sutil entre items ──
        ctk.CTkFrame(
            self._frame_lista,
            height=1,
            fg_color=styles.BG_TERTIARY,
        ).pack(fill="x", padx=8)

        # Hacer clickeable para abrir la carpeta
        filepath = entry.get("filepath", "")
        if filepath:
            carpeta = str(Path(filepath).parent)

            # Bind a todos los labels del item
            for widget in [frame_item, fila, lbl_titulo]:
                widget.bind("<Button-1>", lambda e, c=carpeta: open_folder(c))
                widget.bind("<Enter>", lambda e, f=frame_item: f.configure(fg_color=styles.BG_TERTIARY))
                widget.bind("<Leave>", lambda e, f=frame_item: f.configure(fg_color="transparent"))
                widget.configure(cursor="hand2")

    def _limpiar_historial(self) -> None:
        """Limpia el historial de descargas (archivo JSON y lista visual)."""
        clear_history()
        self._entradas = []
        self._rebuild_list()

    def aplicar_tema(self, t: dict) -> None:
        """Actualiza colores del componente con el tema recibido."""
        self.configure(fg_color=t["bg_card"], border_color=t["border"])
        self._btn_limpiar.configure(
            hover_color=t["bg_hover"],
            text_color=t["text_secondary"],
            border_color=t["border"]
        )
        if hasattr(self, "_label_vacio") and self._label_vacio.winfo_exists():
            self._label_vacio.configure(text_color=t["text_secondary"])


# ─────────────────────────────────────────────────────────────
#  Función auxiliar
# ─────────────────────────────────────────────────────────────

def _formatear_fecha(fecha_iso: str) -> str:
    """
    Convierte una fecha ISO a formato legible corto.

    Args:
        fecha_iso: Fecha en formato ISO 8601 (ej: '2024-01-15T10:30:45')

    Retorna:
        'Hoy', 'Ayer', o la fecha en formato DD/MM
    """
    if not fecha_iso:
        return ""
    try:
        fecha = datetime.fromisoformat(fecha_iso)
        hoy = datetime.now().date()
        diff = (hoy - fecha.date()).days

        if diff == 0:
            return "Hoy"
        elif diff == 1:
            return "Ayer"
        elif diff < 7:
            return f"Hace {diff}d"
        else:
            return fecha.strftime("%d/%m")
    except (ValueError, AttributeError):
        return ""

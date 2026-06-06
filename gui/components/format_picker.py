"""
gui/components/format_picker.py — Selector de calidad y formato
================================================================
Componente adaptativo que muestra opciones diferentes según la plataforma:
- YouTube: selección de calidad (1080p, 720p...) y tipo (Video/Audio MP3)
- TikTok: toggle sin/con marca de agua y opción solo audio
"""

import customtkinter as ctk
from typing import Callable, Optional

from gui import styles
from utils.logger import log_debug


class FormatPickerComponent(ctk.CTkFrame):
    """
    Selector de formato de descarga.
    Se actualiza dinámicamente al cargar la info de un video.
    """

    def __init__(self, parent, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)

        # Estado actual
        self._platform: Optional[str] = None
        self._formats: list[dict] = []    # Formatos disponibles (YouTube)
        self._selected_format_id: Optional[str] = None
        self._audio_only = ctk.BooleanVar(value=False)
        self._no_watermark = ctk.BooleanVar(value=True)  # Por defecto: sin WM

        self._build_ui()

    def _build_ui(self) -> None:
        """Construye el layout del selector (se actualizará según plataforma)."""

        # Contenedor que se reconstruye según plataforma
        self._frame_contenido = ctk.CTkFrame(self, fg_color="transparent")
        self._frame_contenido.pack(fill="x")

        # Estado inicial: instrucción al usuario
        self._label_instruccion = ctk.CTkLabel(
            self._frame_contenido,
            text="Analiza una URL para ver opciones de descarga",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
        )
        self._label_instruccion.pack(pady=4)

    # ─────────────────────────────────────────────────────────
    #  API pública
    # ─────────────────────────────────────────────────────────

    def update_for_platform(self, platform: str, formats: list[dict] = None) -> None:
        """
        Actualiza el componente según la plataforma y formatos disponibles.

        Args:
            platform: 'youtube' o 'tiktok'
            formats: Lista de formatos (solo para YouTube, de get_video_info())
        """
        self._platform = platform
        self._formats = formats or []

        # Limpiar el frame anterior
        for widget in self._frame_contenido.winfo_children():
            widget.destroy()

        if platform == "youtube":
            self._build_youtube_picker()
        elif platform == "tiktok":
            self._build_tiktok_picker()

    def get_download_options(self) -> dict:
        """
        Retorna las opciones seleccionadas por el usuario.

        Retorna:
            dict con:
                - format_id (str): ID del formato (YouTube) o None (TikTok)
                - audio_only (bool): True si solo quiere audio MP3
                - watermark (bool): True si quiere versión con marca de agua (TikTok)
                - quality_label (str): Etiqueta legible de la calidad seleccionada
        """
        opciones = {
            "format_id": self._selected_format_id,
            "audio_only": self._audio_only.get(),
            "watermark": not self._no_watermark.get(),  # Invertido: "sin WM" = watermark=False
            "quality_label": self._get_quality_label(),
        }
        log_debug(f"Opciones de descarga seleccionadas: {opciones}")
        return opciones

    def reset(self) -> None:
        """Vuelve al estado inicial (sin plataforma seleccionada)."""
        self._platform = None
        self._formats = []
        self._selected_format_id = None
        self._audio_only.set(False)
        self._no_watermark.set(True)

        for widget in self._frame_contenido.winfo_children():
            widget.destroy()

        ctk.CTkLabel(
            self._frame_contenido,
            text="Analiza una URL para ver opciones de descarga",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
        ).pack(pady=4)

    # ─────────────────────────────────────────────────────────
    #  Construcción de UI por plataforma
    # ─────────────────────────────────────────────────────────

    def _build_youtube_picker(self) -> None:
        """Construye el selector de calidad para YouTube."""

        # ── Fila: Calidad de video ──
        fila_calidad = ctk.CTkFrame(self._frame_contenido, fg_color="transparent")
        fila_calidad.pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(
            fila_calidad,
            text="Calidad:",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
            width=70,
            anchor="w",
        ).pack(side="left")

        # Preparar opciones del dropdown
        if self._formats:
            opciones_calidad = [f["label"] for f in self._formats]
            valor_inicial = opciones_calidad[0]  # Mejor calidad disponible
            self._selected_format_id = self._formats[0]["format_id"]
        else:
            opciones_calidad = ["Mejor disponible"]
            valor_inicial = "Mejor disponible"
            self._selected_format_id = "best"

        self._dropdown_calidad = ctk.CTkOptionMenu(
            fila_calidad,
            values=opciones_calidad,
            variable=ctk.StringVar(value=valor_inicial),
            command=self._on_calidad_cambiada,
            fg_color=styles.BG_TERTIARY,
            button_color=styles.ACCENT,
            button_hover_color=styles.ACCENT_HOVER,
            dropdown_fg_color=styles.BG_SECONDARY,
            dropdown_hover_color=styles.BG_TERTIARY,
            text_color=styles.TEXT_PRIMARY,
            dropdown_text_color=styles.TEXT_PRIMARY,
            corner_radius=8,
            width=200,
        )
        self._dropdown_calidad.pack(side="left", padx=(0, 8))

        # ── Checkbox: Solo audio MP3 ──
        self._check_audio = ctk.CTkCheckBox(
            self._frame_contenido,
            text="Solo audio (MP3)",
            variable=self._audio_only,
            command=self._on_audio_toggle,
            text_color=styles.TEXT_PRIMARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
            fg_color=styles.ACCENT,
            hover_color=styles.ACCENT_HOVER,
            border_color=styles.BORDER,
        )
        self._check_audio.pack(anchor="w", pady=(0, 4))

    def _build_tiktok_picker(self) -> None:
        """Construye las opciones específicas para TikTok."""

        # ── Toggle: Sin/Con marca de agua ──
        fila_wm = ctk.CTkFrame(self._frame_contenido, fg_color="transparent")
        fila_wm.pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(
            fila_wm,
            text="Marca de agua:",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
            width=120,
            anchor="w",
        ).pack(side="left")

        self._switch_wm = ctk.CTkSwitch(
            fila_wm,
            text="Sin marca de agua",
            variable=self._no_watermark,
            command=self._on_wm_toggle,
            font=styles.font(styles.FONT_SIZE_SMALL),
            text_color=styles.TEXT_PRIMARY,
            progress_color=styles.ACCENT,
            button_color=styles.TEXT_PRIMARY,
            button_hover_color=styles.TEXT_SECONDARY,
        )
        self._switch_wm.pack(side="left")

        # ── Checkbox: Solo audio MP3 ──
        self._check_audio_tk = ctk.CTkCheckBox(
            self._frame_contenido,
            text="Solo audio (MP3)",
            variable=self._audio_only,
            text_color=styles.TEXT_PRIMARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
            fg_color=styles.ACCENT,
            hover_color=styles.ACCENT_HOVER,
            border_color=styles.BORDER,
        )
        self._check_audio_tk.pack(anchor="w", pady=(0, 4))

        # Nota informativa sobre el fallback de marca de agua
        ctk.CTkLabel(
            self._frame_contenido,
            text="ℹ Si no hay versión sin marca de agua, se descargará la estándar",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL - 1),
            anchor="w",
            wraplength=350,
        ).pack(anchor="w")

    # ─────────────────────────────────────────────────────────
    #  Handlers de eventos
    # ─────────────────────────────────────────────────────────

    def _on_calidad_cambiada(self, seleccion: str) -> None:
        """Actualiza el format_id cuando el usuario cambia la calidad."""
        for fmt in self._formats:
            if fmt["label"] == seleccion:
                self._selected_format_id = fmt["format_id"]
                log_debug(f"Calidad seleccionada: {seleccion} (format_id: {fmt['format_id']})")
                return

    def _on_audio_toggle(self) -> None:
        """Deshabilita el selector de calidad cuando se elige solo audio."""
        if hasattr(self, "_dropdown_calidad"):
            estado = "disabled" if self._audio_only.get() else "normal"
            self._dropdown_calidad.configure(state=estado)

    def _on_wm_toggle(self) -> None:
        """Actualiza el texto del switch de marca de agua."""
        sin_wm = self._no_watermark.get()
        texto = "Sin marca de agua" if sin_wm else "Con marca de agua"
        self._switch_wm.configure(text=texto)

    # ─────────────────────────────────────────────────────────
    #  Helper interno
    # ─────────────────────────────────────────────────────────

    def _get_quality_label(self) -> str:
        """Retorna una etiqueta de calidad legible para el historial."""
        if self._audio_only.get():
            return "MP3"
        if self._platform == "tiktok":
            return "Sin WM" if self._no_watermark.get() else "Con WM"
        if self._selected_format_id and self._formats:
            for fmt in self._formats:
                if fmt["format_id"] == self._selected_format_id:
                    return fmt["label"]
        return "Mejor disponible"

    def aplicar_tema(self, t: dict) -> None:
        """Actualiza colores del componente con el tema recibido."""
        self._label_instruccion.configure(text_color=t["text_secondary"])
        if hasattr(self, "_dropdown_calidad"):
            self._dropdown_calidad.configure(
                fg_color=t["bg_input"],
                button_color=t["accent_primary"],
                button_hover_color=t["accent_hover"],
                dropdown_fg_color=t["bg_card"],
                dropdown_hover_color=t["bg_hover"],
                text_color=t["text_primary"],
                dropdown_text_color=t["text_primary"]
            )
        if hasattr(self, "_check_audio"):
            self._check_audio.configure(
                text_color=t["text_primary"],
                fg_color=t["accent_primary"],
                hover_color=t["accent_hover"],
                border_color=t["border"]
            )
        if hasattr(self, "_check_audio_tk"):
            self._check_audio_tk.configure(
                text_color=t["text_primary"],
                fg_color=t["accent_primary"],
                hover_color=t["accent_hover"],
                border_color=t["border"]
            )
        if hasattr(self, "_switch_wm"):
            self._switch_wm.configure(
                text_color=t["text_primary"],
                progress_color=t["accent_primary"],
                button_color=t["text_primary"],
                button_hover_color=t["text_secondary"]
            )

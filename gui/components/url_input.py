"""
gui/components/url_input.py — Campo de entrada de URL
======================================================
Componente visual que contiene el campo de texto para la URL,
el botón "Pegar" y el indicador de plataforma detectada.
"""

import customtkinter as ctk
from typing import Callable, Optional

from gui import styles
from utils.clipboard import get_clipboard_url, is_valid_url
from downloader.detector import detect_platform, normalize_url
from utils.logger import log_debug


class URLInputComponent(ctk.CTkFrame):
    """
    Componente de entrada de URL con:
    - Campo de texto para pegar/escribir la URL
    - Botón "Pegar" que lee el portapapeles automáticamente
    - Botón "Analizar" para obtener información del video
    - Indicador de plataforma detectada (YouTube / TikTok)
    """

    def __init__(
        self,
        parent,
        on_analyze: Callable[[str, str], None],
        **kwargs
    ):
        """
        Args:
            parent: Widget padre de CTk
            on_analyze: Función llamada cuando se presiona "Analizar".
                Recibe (url: str, platform: str) como argumentos.
        """
        super().__init__(parent, fg_color="transparent", **kwargs)

        self._on_analyze = on_analyze
        self._platform_detected: Optional[str] = None

        self._build_ui()

    def _build_ui(self) -> None:
        """Construye todos los elementos visuales del componente."""

        # ── Fila 1: Campo URL + botón Pegar ──
        fila_url = ctk.CTkFrame(self, fg_color="transparent")
        fila_url.pack(fill="x", padx=0, pady=(0, 8))

        # Campo de texto de la URL
        self._entry_url = ctk.CTkEntry(
            fila_url,
            placeholder_text="Pega aquí la URL de YouTube o TikTok...",
            height=42,
            **styles.ENTRY_KWARGS,
        )
        self._entry_url.pack(side="left", fill="x", expand=True, padx=(0, 8))

        # Al presionar Enter en el campo, analizar la URL
        self._entry_url.bind("<Return>", lambda e: self._on_analizar_click())

        # Botón Pegar (lee el portapapeles)
        self._btn_pegar = ctk.CTkButton(
            fila_url,
            text=f"{styles.ICON_PASTE} Pegar",
            width=90,
            height=42,
            command=self._pegar_desde_portapapeles,
            **styles.BUTTON_SECONDARY_KWARGS,
        )
        self._btn_pegar.pack(side="left")

        # ── Fila 2: Botón Analizar + indicador de plataforma ──
        fila_accion = ctk.CTkFrame(self, fg_color="transparent")
        fila_accion.pack(fill="x", padx=0)

        # Botón principal de análisis
        self._btn_analizar = ctk.CTkButton(
            fila_accion,
            text=f"{styles.ICON_DOWNLOAD}  Analizar URL",
            height=42,
            width=160,
            command=self._on_analizar_click,
            **styles.BUTTON_PRIMARY_KWARGS,
        )
        self._btn_analizar.pack(side="left", padx=(0, 12))

        # Indicador de plataforma (aparece después del análisis)
        self._label_plataforma = ctk.CTkLabel(
            fila_accion,
            text="",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_NORMAL),
        )
        self._label_plataforma.pack(side="left")

    # ─────────────────────────────────────────────────────────
    #  Métodos de interacción
    # ─────────────────────────────────────────────────────────

    def _pegar_desde_portapapeles(self) -> None:
        """Lee la URL del portapapeles y la coloca en el campo de texto."""
        texto = get_clipboard_url()

        if texto:
            self._entry_url.delete(0, "end")
            self._entry_url.insert(0, texto)
            log_debug(f"URL pegada desde portapapeles: {texto[:60]}")

            # Si parece una URL válida, analizar automáticamente
            if is_valid_url(texto):
                self._on_analizar_click()
        else:
            self._mostrar_plataforma("", error=True, mensaje="Portapapeles vacío")

    def _on_analizar_click(self) -> None:
        """Valida la URL y llama al callback on_analyze con la plataforma detectada."""
        url = self._entry_url.get().strip()

        if not url:
            self._mostrar_plataforma("", error=True, mensaje="Ingresa una URL primero")
            return

        # Normalizar URL (agregar https:// si falta)
        url = normalize_url(url)

        try:
            plataforma = detect_platform(url)
            self._platform_detected = plataforma
            self._mostrar_plataforma(plataforma)

            # Llamar al callback de la ventana principal
            self._on_analyze(url, plataforma)

        except ValueError as e:
            self._platform_detected = None
            self._mostrar_plataforma("", error=True, mensaje=str(e))

    def _mostrar_plataforma(
        self,
        plataforma: str,
        error: bool = False,
        mensaje: str = ""
    ) -> None:
        """
        Actualiza el indicador de plataforma con ícono y color.

        Args:
            plataforma: 'youtube', 'tiktok' o '' para limpiar
            error: Si True, muestra el mensaje en rojo
            mensaje: Texto personalizado (se usa si plataforma está vacía)
        """
        if error:
            self._label_plataforma.configure(
                text=f"{styles.ICON_ERROR}  {mensaje}",
                text_color=styles.ERROR,
            )
        elif plataforma == "youtube":
            self._label_plataforma.configure(
                text=f"{styles.ICON_YOUTUBE}  YouTube detectado  {styles.ICON_SUCCESS}",
                text_color=styles.SUCCESS,
            )
        elif plataforma == "tiktok":
            self._label_plataforma.configure(
                text=f"{styles.ICON_TIKTOK}  TikTok detectado  {styles.ICON_SUCCESS}",
                text_color=styles.SUCCESS,
            )
        else:
            self._label_plataforma.configure(text="", text_color=styles.TEXT_SECONDARY)

    # ─────────────────────────────────────────────────────────
    #  API pública
    # ─────────────────────────────────────────────────────────

    def get_url(self) -> str:
        """Retorna la URL actual del campo de texto, normalizada."""
        return normalize_url(self._entry_url.get().strip())

    def set_url(self, url: str) -> None:
        """Establece una URL en el campo de texto."""
        self._entry_url.delete(0, "end")
        self._entry_url.insert(0, url)

    def get_platform(self) -> Optional[str]:
        """Retorna la plataforma detectada o None."""
        return self._platform_detected

    def set_enabled(self, enabled: bool) -> None:
        """Habilita o deshabilita el componente durante una descarga."""
        estado = "normal" if enabled else "disabled"
        self._entry_url.configure(state=estado)
        self._btn_pegar.configure(state=estado)
        self._btn_analizar.configure(state=estado)

    def aplicar_tema(self, t: dict) -> None:
        """Actualiza colores del componente con el tema recibido."""
        self._entry_url.configure(
            fg_color=t["bg_input"],
            text_color=t["text_primary"],
            border_color=t["border"],
            placeholder_text_color=t["text_secondary"]
        )
        self._btn_pegar.configure(
            fg_color=t["bg_input"],
            hover_color=t["bg_hover"],
            text_color=t["text_primary"],
            border_color=t["border"]
        )
        self._btn_analizar.configure(
            fg_color=t["accent_primary"],
            hover_color=t["accent_hover"],
            text_color=t["text_primary"]
        )
        if not self._label_plataforma.cget("text"):
            self._label_plataforma.configure(text_color=t["text_secondary"])

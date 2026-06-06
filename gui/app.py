"""
gui/app.py — Ventana principal de VideoSaver
============================================
Integra todos los componentes en una ventana CustomTkinter con dos pestañas:
1. "Individual" — descarga de un video a la vez
2. "Lote" — cola de múltiples URLs

Todas las descargas se ejecutan en hilos separados para no bloquear la GUI.
Las actualizaciones a la GUI se hacen con .after() para ser thread-safe.
"""

import threading
from datetime import datetime
from pathlib import Path
from typing import Optional

import customtkinter as ctk
from tkinter import filedialog, messagebox

from config import (
    APP_NAME,
    APP_VERSION,
    WINDOW_WIDTH,
    WINDOW_HEIGHT,
    DEFAULT_DOWNLOAD_DIR,
    DOWNLOADS_BASE,
    DIR_YOUTUBE,
    DIR_TIKTOK,
    DIR_LOTE_YOUTUBE,
    DIR_LOTE_TIKTOK,
    ASSETS_DIR,
)
from gui import styles
from gui.components.url_input import URLInputComponent
from gui.components.thumbnail import ThumbnailComponent
from gui.components.format_picker import FormatPickerComponent
from gui.components.progress_bar import ProgressBarComponent
from gui.components.history import HistoryComponent
from downloader import youtube, tiktok
from downloader.processor import check_ffmpeg
from utils.file_manager import save_to_history, open_folder
from utils.download_queue import DownloadQueue, DownloadStatus
from utils.updater import check_ytdlp_update, update_ytdlp
import traceback
import sys
from utils.logger import log_debug, log_info, log_warning, log_error

def _global_exception_handler(exc_type, exc_value, exc_tb):
    """Manejador global de excepciones para evitar que la UI se congele silenciosamente."""
    error_msg = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    log_error(f"Excepción no manejada: {error_msg}")
    
    # Intentar mostrar popup si tk está inicializado
    try:
        from tkinter import messagebox
        messagebox.showerror(
            "Error inesperado", 
            f"Ocurrió un error inesperado. Por favor reinicia la aplicación.\n\n{str(exc_value)}"
        )
    except:
        pass

sys.excepthook = _global_exception_handler


class VideoSaverApp(ctk.CTk):
    """
    Ventana principal de VideoSaver.
    Hereda de CTk (CustomTkinter) que es una extensión de Tkinter.
    """

    def __init__(self):
        super().__init__()

        # ── Configuración de la ventana ──
        self.title(f"{APP_NAME} v{APP_VERSION}")
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.resizable(False, False)
        self.configure(fg_color=styles.BG_PRIMARY)

        # Establecer ícono si existe
        icon_path = ASSETS_DIR / "icon.ico"
        if icon_path.exists():
            self.iconbitmap(str(icon_path))

        # ── Inicializar fuentes (deben crearse DESPUÉS de la ventana) ──
        styles.init_fonts()

        # ── Estado de la aplicación ──
        # Carpeta raíz de VideoSaver (el label mostrará la subcarpeta activa según plataforma)
        self._carpeta_destino = str(DOWNLOADS_BASE)
        self._info_video: Optional[dict] = None   # Info del video actual
        self._platform: Optional[str] = None       # 'youtube' o 'tiktok'
        self._descargando = False                  # True mientras hay descarga activa
        self._hilo_descarga: Optional[threading.Thread] = None

        # Control del hilo de análisis de información
        self._hilo_info: Optional[threading.Thread] = None
        self._cancel_info_event: threading.Event = threading.Event()

        # Cola de descargas para la pestaña "Lote"
        self._cola = DownloadQueue()
        self._tareas_lote: dict[str, dict] = {}  # id -> {url, estado, widgets}

        # ── Verificar FFmpeg ──
        self._ffmpeg_ok = check_ffmpeg()
        if not self._ffmpeg_ok:
            log_warning("FFmpeg no encontrado. Las conversiones a MP3 no estarán disponibles.")

        # ── Construir UI ──
        self._build_ui()

        # Al cerrar la ventana, cancelar descargas activas
        self.protocol("WM_DELETE_WINDOW", self._on_cerrar)
        self.report_callback_exception = _global_exception_handler

        log_info(f"{APP_NAME} iniciado. FFmpeg: {'OK' if self._ffmpeg_ok else 'NO ENCONTRADO'}")

    # ═══════════════════════════════════════════════════════════
    #  Construcción de la interfaz principal
    # ═══════════════════════════════════════════════════════════

    def _build_ui(self) -> None:
        """Construye toda la interfaz de la ventana principal."""
        self._frames_cards = []

        # ── Header / Título ──
        self._build_header()

        # ── Pestañas principales ──
        self._tabview = ctk.CTkTabview(
            self,
            fg_color=styles.BG_PRIMARY,
            segmented_button_fg_color=styles.BG_SECONDARY,
            segmented_button_selected_color=styles.ACCENT,
            segmented_button_selected_hover_color=styles.ACCENT_HOVER,
            segmented_button_unselected_color=styles.BG_SECONDARY,
            segmented_button_unselected_hover_color=styles.BG_TERTIARY,
            text_color=styles.TEXT_PRIMARY,
            corner_radius=12,
        )
        self._tabview.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        # Agregar las dos pestañas
        self._tabview.add("⬇  Individual")
        self._tabview.add("☰  Lote")

        # Construir contenido de cada pestaña
        self._build_tab_individual()
        self._build_tab_lote()

        # Verificar FFmpeg y mostrar advertencia si no está disponible
        if not self._ffmpeg_ok:
            self.after(1000, self._mostrar_advertencia_ffmpeg)

    def _build_header(self) -> None:
        """Construye el encabezado de la app con logo y título."""
        from gui.styles import get_theme
        t = get_theme()

        self._frame_header = ctk.CTkFrame(self, fg_color=t["bg_frame"], border_color=t["border"], border_width=1, height=60, corner_radius=0)
        self._frame_header.pack(fill="x")
        self._frame_header.pack_propagate(False)

        # Frame header con grid de 3 columnas
        self._frame_header.columnconfigure(0, weight=0)  # Botón tema (izquierda)
        self._frame_header.columnconfigure(1, weight=1)  # Título (centro)
        self._frame_header.columnconfigure(2, weight=0)  # Botones acción (derecha)

        # Botón de tema — columna izquierda
        self._btn_tema = ctk.CTkButton(
            self._frame_header,
            text="🌙 Oscuro" if t["name"] == "dark" else "☀ Claro",
            width=100,
            fg_color=t["bg_input"],
            hover_color=t["bg_hover"],
            text_color=t["text_secondary"],
            border_width=1,
            border_color=t["border"],
            command=self._toggle_tema
        )
        self._btn_tema.grid(row=0, column=0, padx=(12, 0), pady=8, sticky="w")

        # Título — columna central
        self._label_titulo_app = ctk.CTkLabel(
            self._frame_header,
            text="↓ VideoSaver  v1.0.0",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
            text_color=t["accent_primary"]
        )
        self._label_titulo_app.grid(row=0, column=1, pady=8)

        # Frame botones derecha — columna derecha
        frame_btns = ctk.CTkFrame(self._frame_header, fg_color="transparent")
        frame_btns.grid(row=0, column=2, padx=(0, 12), pady=8, sticky="e")

        self._btn_reiniciar = ctk.CTkButton(
            frame_btns,
            text="↺ Reiniciar",
            width=105,
            fg_color=t["accent_warning"],
            hover_color=t["accent_warning_hover"],
            text_color="#ffffff",
            command=self._reiniciar_app
        )
        self._btn_reiniciar.pack(side="left", padx=(0, 6))

        self._btn_actualizar = ctk.CTkButton(
            frame_btns,
            text="↑ Actualizar yt-dlp",
            width=140,
            fg_color=t["bg_input"],
            hover_color=t["bg_hover"],
            text_color=t["text_secondary"],
            border_width=1,
            border_color=t["border"],
            command=self._actualizar_ytdlp
        )
        self._btn_actualizar.pack(side="left")

    # ═══════════════════════════════════════════════════════════
    #  Pestaña "Individual"
    # ═══════════════════════════════════════════════════════════

    def _build_tab_individual(self) -> None:
        """Construye el contenido de la pestaña de descarga individual."""
        tab = self._tabview.tab("⬇  Individual")
        tab.configure(fg_color="transparent")

        # Scrollable para que quepan todos los elementos
        scroll = ctk.CTkScrollableFrame(
            tab,
            fg_color="transparent",
            scrollbar_button_color=styles.BG_TERTIARY,
            scrollbar_button_hover_color=styles.BORDER,
        )
        scroll.pack(fill="both", expand=True)

        # ── Sección 1: Entrada de URL ──
        frame_url = ctk.CTkFrame(scroll, **styles.CARD_FRAME_KWARGS)
        frame_url.pack(fill="x", padx=4, pady=(4, 8))
        self._frames_cards.append(frame_url)

        ctk.CTkLabel(
            frame_url,
            text="URL del video",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL, weight="bold"),
            anchor="w",
        ).pack(fill="x", padx=16, pady=(12, 6))

        self._url_input = URLInputComponent(
            frame_url,
            on_analyze=self._on_url_analizada,
        )
        self._url_input.pack(fill="x", padx=16, pady=(0, 12))

        # ── Sección 2: Info del video (thumbnail + detalles) ──
        frame_info = ctk.CTkFrame(scroll, **styles.CARD_FRAME_KWARGS)
        frame_info.pack(fill="x", padx=4, pady=(0, 8))
        self._frames_cards.append(frame_info)

        frame_info_inner = ctk.CTkFrame(frame_info, fg_color="transparent")
        frame_info_inner.pack(fill="x", padx=16, pady=12)

        # Thumbnail (izquierda)
        self._thumbnail = ThumbnailComponent(frame_info_inner)
        self._thumbnail.pack(side="left", padx=(0, 16))

        # Detalles del video (derecha)
        frame_detalles = ctk.CTkFrame(frame_info_inner, fg_color="transparent")
        frame_detalles.pack(side="left", fill="both", expand=True)

        self._label_titulo = ctk.CTkLabel(
            frame_detalles,
            text="Analiza una URL para ver el video",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_NORMAL, weight="bold"),
            anchor="w",
            wraplength=350,
        )
        self._label_titulo.pack(fill="x", pady=(0, 4))

        self._label_duracion = ctk.CTkLabel(
            frame_detalles,
            text="",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
            anchor="w",
        )
        self._label_duracion.pack(fill="x", pady=(0, 8))

        # ── Selector de formato (dentro de frame_detalles) ──
        self._format_picker = FormatPickerComponent(frame_detalles)
        self._format_picker.pack(fill="x", pady=(0, 8))

        # ── Botones: Iniciar + Cancelar ──
        frame_botones = ctk.CTkFrame(frame_detalles, fg_color="transparent")
        frame_botones.pack(fill="x")

        self._btn_descargar = ctk.CTkButton(
            frame_botones,
            text=f"{styles.ICON_DOWNLOAD}  Iniciar descarga",
            height=40,
            command=self._iniciar_descarga_individual,
            state="disabled",
            **styles.BUTTON_PRIMARY_KWARGS,
        )
        self._btn_descargar.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self._btn_cancelar = ctk.CTkButton(
            frame_botones,
            text=f"{styles.ICON_CANCEL}  Cancelar",
            height=40,
            width=100,
            command=self._cancelar_descarga,
            state="disabled",
            **styles.BUTTON_DANGER_KWARGS,
        )
        self._btn_cancelar.pack(side="left")

        # ── Sección 3: Barra de progreso ──
        frame_progreso = ctk.CTkFrame(scroll, **styles.CARD_FRAME_KWARGS)
        frame_progreso.pack(fill="x", padx=4, pady=(0, 8))
        self._frames_cards.append(frame_progreso)

        self._progress_bar = ProgressBarComponent(frame_progreso)
        self._progress_bar.pack(fill="x", padx=16, pady=12)

        # Label de estado adicional para advertencias (ej: fallback TikTok WM)
        self._label_aviso = ctk.CTkLabel(
            frame_progreso,
            text="",
            text_color=styles.WARNING,
            font=styles.font(styles.FONT_SIZE_SMALL),
            anchor="w",
            wraplength=550,
        )
        self._label_aviso.pack(fill="x", padx=16, pady=(0, 8))

        # ── Sección 4: Carpeta de destino ──
        self._build_carpeta_section(scroll)

        # ── Sección 5: Historial ──
        self._history = HistoryComponent(scroll)
        self._history.pack(fill="x", padx=4, pady=(0, 8))

    def _build_carpeta_section(self, parent) -> None:
        """Sección de selección de carpeta de destino."""
        frame = ctk.CTkFrame(parent, **styles.CARD_FRAME_KWARGS)
        frame.pack(fill="x", padx=4, pady=(0, 8))
        self._frames_cards.append(frame)

        fila = ctk.CTkFrame(frame, fg_color="transparent")
        fila.pack(fill="x", padx=16, pady=10)

        ctk.CTkLabel(
            fila,
            text=f"{styles.ICON_FOLDER}",
            text_color=styles.ACCENT,
            font=styles.font(styles.FONT_SIZE_LARGE),
        ).pack(side="left", padx=(0, 8))

        # Label con la ruta base de VideoSaver
        self._label_carpeta = ctk.CTkLabel(
            fila,
            text=self._truncar_ruta(str(DOWNLOADS_BASE)),
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
            anchor="w",
        )
        self._label_carpeta.pack(side="left", fill="x", expand=True)

        # Botón cambiar carpeta
        ctk.CTkButton(
            fila,
            text="Cambiar",
            width=80,
            height=30,
            command=self._cambiar_carpeta,
            **styles.BUTTON_SECONDARY_KWARGS,
        ).pack(side="right", padx=(8, 0))

        # Botón abrir carpeta
        ctk.CTkButton(
            fila,
            text="Abrir",
            width=70,
            height=30,
            command=lambda: open_folder(self._carpeta_destino),
            **styles.BUTTON_SECONDARY_KWARGS,
        ).pack(side="right", padx=(8, 0))

        # Nota informativa de subcarpetas
        ctk.CTkLabel(
            frame,
            text=f"  {styles.ICON_YOUTUBE} YouTube → ...\\VideoSaver\\youtube\\     "
                 f"{styles.ICON_TIKTOK} TikTok → ...\\VideoSaver\\tiktok\\",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL - 1),
            anchor="w",
        ).pack(fill="x", padx=16, pady=(0, 8))

    # ═══════════════════════════════════════════════════════════
    #  Pestaña "Lote"
    # ═══════════════════════════════════════════════════════════

    def _build_tab_lote(self) -> None:
        """Construye el contenido de la pestaña de descarga en lote."""
        tab = self._tabview.tab("☰  Lote")
        tab.configure(fg_color="transparent")

        # ── Instrucción ──
        ctk.CTkLabel(
            tab,
            text="Pega una URL por línea (YouTube o TikTok):",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
            anchor="w",
        ).pack(fill="x", padx=4, pady=(4, 4))

        # ── Campo multilínea de URLs ──
        self._texto_lote = ctk.CTkTextbox(
            tab,
            height=120,
            fg_color=styles.BG_TERTIARY,
            border_color=styles.BORDER,
            text_color=styles.TEXT_PRIMARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
            corner_radius=8,
            border_width=1,
        )
        self._texto_lote.pack(fill="x", padx=4, pady=(0, 8))

        # ── Botones de control ──
        frame_botones = ctk.CTkFrame(tab, fg_color="transparent")
        frame_botones.pack(fill="x", padx=4, pady=(0, 8))

        self._btn_iniciar_lote = ctk.CTkButton(
            frame_botones,
            text=f"{styles.ICON_DOWNLOAD}  Iniciar todo",
            height=38,
            command=self._iniciar_descarga_lote,
            **styles.BUTTON_PRIMARY_KWARGS,
        )
        self._btn_iniciar_lote.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self._btn_cancelar_lote = ctk.CTkButton(
            frame_botones,
            text=f"{styles.ICON_CANCEL}  Cancelar todo",
            height=38,
            width=130,
            command=self._cancelar_lote,
            state="disabled",
            **styles.BUTTON_DANGER_KWARGS,
        )
        self._btn_cancelar_lote.pack(side="left")

        # ── Lista de estado por URL ──
        ctk.CTkLabel(
            tab,
            text="Estado de cada descarga:",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
            anchor="w",
        ).pack(fill="x", padx=4)

        self._frame_estado_lote = ctk.CTkScrollableFrame(
            tab,
            fg_color=styles.BG_SECONDARY,
            corner_radius=8,
            scrollbar_button_color=styles.BG_TERTIARY,
            scrollbar_button_hover_color=styles.BORDER,
        )
        self._frame_estado_lote.pack(fill="both", expand=True, padx=4, pady=(4, 0))

        self._label_lote_vacio = ctk.CTkLabel(
            self._frame_estado_lote,
            text="No hay descargas en cola",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
        )
        self._label_lote_vacio.pack(pady=20)

    # ═══════════════════════════════════════════════════════════
    #  Lógica de descarga individual
    # ═══════════════════════════════════════════════════════════

    def _on_url_analizada(self, url: str, platform: str) -> None:
        """
        Callback llamado cuando el componente URL detecta la plataforma.
        Inicia la carga de información del video en un hilo separado.

        Args:
            url: URL completa del video
            platform: 'youtube' o 'tiktok'
        """
        # ── Cancelar análisis anterior si aún está en curso ──
        # Señalar al hilo anterior que debe descartar su resultado
        self._cancel_info_event.set()

        # Esperar a que el hilo anterior termine (con timeout de seguridad)
        if self._hilo_info is not None and self._hilo_info.is_alive():
            log_info("InfoLoader anterior aún vivo — esperando que termine...")
            self._hilo_info.join(timeout=1.0)  # máx. 1 s; el hilo es daemon, no bloquea el cierre

        # Crear un nuevo evento de cancelación limpio para este análisis
        self._cancel_info_event = threading.Event()

        self._platform = platform
        self._info_video = None

        # Resetear UI
        self._thumbnail.reset()
        self._format_picker.reset()
        self._label_titulo.configure(text="Cargando información...")
        self._label_duracion.configure(text="")
        self._btn_descargar.configure(state="disabled")
        self._label_aviso.configure(text="")
        self._progress_bar.set_loading("Obteniendo información del video...")

        # Capturar el evento de este análisis para que el hilo lo use
        cancel_event = self._cancel_info_event

        # Cargar info en hilo separado
        hilo = threading.Thread(
            target=self._cargar_info_video,
            args=(url, platform, cancel_event),
            daemon=True,
            name="InfoLoader"
        )
        self._hilo_info = hilo
        hilo.start()

    def _cargar_info_video(
        self, url: str, platform: str, cancel_event: threading.Event
    ) -> None:
        """
        Carga la información del video en un hilo de fondo.
        Actualiza la GUI via .after() al terminar.

        Args:
            url: URL del video
            platform: 'youtube' o 'tiktok'
            cancel_event: Event que se activa si el usuario inicia un nuevo análisis
                          antes de que éste termine. Si está activado, el resultado
                          se descarta silenciosamente para no pisar el estado nuevo.
        """
        try:
            if platform == "youtube":
                info = youtube.get_video_info(url)
            else:
                info = tiktok.get_video_info(url)

            # Si el usuario ya inició otro análisis, descartar este resultado
            if cancel_event.is_set():
                log_info("InfoLoader: resultado descartado (análisis cancelado).")
                return

            # Actualizar GUI en el hilo principal
            self.after(0, lambda: self._mostrar_info_video(info, url, platform))

        except (ValueError, ConnectionError) as e:
            if cancel_event.is_set():
                return
            self.after(0, lambda msg=str(e): self._mostrar_error_info(msg))
        except Exception as e:
            if cancel_event.is_set():
                return
            error_msg = str(e)
            # ── Detectar error específico de TikTok desactualizado ──
            if "Unexpected response from webpage request" in error_msg:
                msg_amigable = (
                    "TikTok cambió su API y la versión actual de yt-dlp no la reconoce.\n\n"
                    "Solución: haz clic en '↑ Actualizar yt-dlp' en la barra superior\n"
                    "o abre una terminal y ejecuta:\n\n"
                    "    pip install -U yt-dlp\n\n"
                    "Luego reinicia la aplicación."
                )
                self.after(0, lambda m=msg_amigable: self._mostrar_error_info(m))
            else:
                self.after(0, lambda msg=error_msg: self._mostrar_error_info(
                    f"Error al obtener información: {msg}"
                ))

    def _mostrar_info_video(self, info: dict, url: str, platform: str) -> None:
        """
        Muestra la información del video en la GUI.
        Se ejecuta en el hilo principal.
        """
        try:
            self._info_video = info
            self._info_video["url"] = url
            self._info_video["platform"] = platform

            # Título
            titulo = info.get("title", "Sin título")
            if len(titulo) > 60:
                titulo = titulo[:60] + "..."
            self._label_titulo.configure(text=titulo, text_color=styles.TEXT_PRIMARY)

            # Duración + info extra
            duracion = info.get("duration_str", "")
            autor = info.get("uploader") or info.get("author", "")
            info_extra = f"⏱ {duracion}"
            if autor:
                info_extra += f"  •  {autor}"
            self._label_duracion.configure(text=info_extra, text_color=styles.TEXT_SECONDARY)

            # Thumbnail
            thumbnail_url = info.get("thumbnail_url", "")
            if thumbnail_url:
                self._thumbnail.load_from_url(thumbnail_url)

            # Selector de formato
            formatos = info.get("available_formats", [])
            self._format_picker.update_for_platform(platform, formatos)

            # Habilitar botón de descarga
            self._btn_descargar.configure(state="normal")

            # Resetear barra de progreso
            self._progress_bar.set_idle()

            log_info(f"Info mostrada: '{titulo}' ({platform})")
        except Exception as e:
            log_error(f"Error en _mostrar_info_video: {e}\n{traceback.format_exc()}")
            self._mostrar_error_info("Error interno al mostrar información del video.")

    def _mostrar_error_info(self, mensaje: str) -> None:
        """Muestra un error al cargar la info del video."""
        self._label_titulo.configure(
            text=f"{styles.ICON_ERROR}  {mensaje}",
            text_color=styles.ERROR,
        )
        self._label_duracion.configure(text="")
        self._progress_bar.set_error(mensaje)
        log_error(f"Error al cargar info: {mensaje}")

    def _iniciar_descarga_individual(self) -> None:
        """Inicia la descarga del video actual en un hilo separado."""
        if not self._info_video:
            messagebox.showwarning(
                "Sin video",
                "Por favor analiza una URL primero."
            )
            return

        if self._descargando:
            messagebox.showwarning(
                "Descarga en progreso",
                "Ya hay una descarga activa. Espera a que termine o cancélala."
            )
            return

        # Verificar FFmpeg si se va a usar MP3
        opciones = self._format_picker.get_download_options()
        if opciones.get("audio_only") and not self._ffmpeg_ok:
            messagebox.showerror(
                "FFmpeg requerido",
                "Para descargar audio MP3 necesitas instalar FFmpeg.\n"
                "Descárgalo en: https://ffmpeg.org/download.html"
            )
            return

        # Deshabilitar controles durante la descarga
        self._set_ui_descargando(True)
        self._label_aviso.configure(text="")

        # Iniciar descarga en hilo separado
        self._hilo_descarga = threading.Thread(
            target=self._ejecutar_descarga,
            args=(self._info_video, opciones),
            daemon=True,
            name="Downloader"
        )
        self._hilo_descarga.start()

    def _ejecutar_descarga(self, info: dict, opciones: dict) -> None:
        """
        Ejecuta la descarga real. Se ejecuta en un hilo separado.

        Args:
            info: Información del video (de get_video_info)
            opciones: Opciones seleccionadas por el usuario
        """
        url = info["url"]
        platform = info["platform"]
        cancel_event = threading.Event()
        self._cancel_event_individual = cancel_event

        def progress_hook(d: dict) -> None:
            """Hook que actualiza la GUI con el progreso."""
            # Siempre actualizar en el hilo principal con .after()
            self.after(0, lambda data=d: self._progress_bar.update_from_hook(data))

        try:
            if platform == "youtube":
                output_dir = str(DIR_YOUTUBE)   # Downloads/VideoSaver/youtube/
                if opciones.get("audio_only"):
                    ruta = youtube.download_audio_mp3(
                        url=url,
                        output_dir=output_dir,
                        progress_hook=progress_hook,
                        cancel_event=cancel_event,
                    )
                else:
                    ruta = youtube.download_video(
                        url=url,
                        format_id=opciones.get("format_id", "best"),
                        output_dir=output_dir,
                        progress_hook=progress_hook,
                        cancel_event=cancel_event,
                    )

            else:  # TikTok
                output_dir = str(DIR_TIKTOK)    # Downloads/VideoSaver/tiktok/

                def status_cb(msg: str) -> None:
                    """Muestra advertencias de TikTok en la GUI."""
                    self.after(0, lambda m=msg: self._label_aviso.configure(text=m))

                if opciones.get("audio_only"):
                    ruta = tiktok.download_audio_mp3(
                        url=url,
                        output_dir=output_dir,
                        progress_hook=progress_hook,
                        cancel_event=cancel_event,
                    )
                else:
                    resultado = tiktok.download_video(
                        url=url,
                        output_dir=output_dir,
                        progress_hook=progress_hook,
                        watermark=opciones.get("watermark", False),
                        cancel_event=cancel_event,
                        status_callback=status_cb,
                    )
                    ruta = resultado["filepath"]

            # ── Descarga exitosa ──
            self.after(0, lambda r=ruta: self._on_descarga_exitosa(r, info, opciones))

        except Exception as e:
            error_msg = str(e)
            if "cancelada" in error_msg.lower():
                self.after(0, self._on_descarga_cancelada)
            else:
                self.after(0, lambda msg=error_msg: self._on_descarga_error(msg))

    def _on_descarga_exitosa(self, ruta: str, info: dict, opciones: dict) -> None:
        """Maneja la descarga completada exitosamente."""
        self._set_ui_descargando(False)

        # Guardar en historial
        entrada = {
            "title": info.get("title", "Sin título"),
            "platform": info.get("platform", ""),
            "quality": opciones.get("quality_label", ""),
            "filepath": ruta,
            "date": datetime.now().isoformat(),
        }
        save_to_history(entrada)
        self._history.add_entry(entrada)

        log_info(f"Descarga exitosa: {ruta}")

    def _on_descarga_cancelada(self) -> None:
        """Maneja la descarga cancelada por el usuario."""
        self._set_ui_descargando(False)
        self._progress_bar.set_cancelled()

    def _on_descarga_error(self, mensaje: str) -> None:
        """Maneja un error durante la descarga."""
        self._set_ui_descargando(False)
        self._progress_bar.set_error(mensaje)

        # Mostrar mensaje de error amigable
        mensaje_usuario = _mapear_error(mensaje)
        messagebox.showerror("Error de descarga", mensaje_usuario)
        log_error(f"Error de descarga: {mensaje}")

    def _cancelar_descarga(self) -> None:
        """Cancela la descarga individual activa."""
        if hasattr(self, "_cancel_event_individual"):
            self._cancel_event_individual.set()
            log_info("Descarga individual cancelada por el usuario.")

    def _set_ui_descargando(self, descargando: bool) -> None:
        """
        Habilita o deshabilita controles según si hay una descarga activa.

        Args:
            descargando: True para deshabilitar controles, False para habilitarlos
        """
        self._descargando = descargando

        # Botón descargar
        self._btn_descargar.configure(state="disabled" if descargando else "normal")

        # Botón cancelar (inverso)
        self._btn_cancelar.configure(state="normal" if descargando else "disabled")

        # Componente URL
        self._url_input.set_enabled(not descargando)

    # ═══════════════════════════════════════════════════════════
    #  Lógica de descarga en lote
    # ═══════════════════════════════════════════════════════════

    def _iniciar_descarga_lote(self) -> None:
        """Inicia la descarga en lote de todas las URLs del campo de texto."""
        texto = self._texto_lote.get("1.0", "end").strip()
        urls = [l.strip() for l in texto.splitlines() if l.strip()]

        if not urls:
            messagebox.showwarning(
                "Sin URLs",
                "Pega al menos una URL en el campo de texto."
            )
            return

        # Limpiar lista de estado anterior
        for widget in self._frame_estado_lote.winfo_children():
            widget.destroy()
        self._tareas_lote.clear()

        # Crear una nueva cola
        self._cola = DownloadQueue()

        # Agregar cada URL como tarea
        for idx, url in enumerate(urls):
            task_id = f"lote_{idx}"
            self._agregar_tarea_lote(task_id, url)

        # Iniciar la cola
        self._cola.start()
        self._btn_iniciar_lote.configure(state="disabled")
        self._btn_cancelar_lote.configure(state="normal")

    def _agregar_tarea_lote(self, task_id: str, url: str) -> None:
        """
        Agrega una tarea a la cola y crea su fila de estado en la GUI.

        Args:
            task_id: Identificador único de la tarea
            url: URL a descargar
        """
        # Detectar plataforma
        try:
            from downloader.detector import detect_platform, normalize_url
            url = normalize_url(url)
            platform = detect_platform(url)
        except ValueError:
            platform = "desconocida"

        # ── Crear fila de estado en la GUI ──
        frame_fila = ctk.CTkFrame(
            self._frame_estado_lote,
            fg_color=styles.BG_TERTIARY,
            corner_radius=6,
        )
        frame_fila.pack(fill="x", padx=4, pady=2)

        fila_inner = ctk.CTkFrame(frame_fila, fg_color="transparent")
        fila_inner.pack(fill="x", padx=8, pady=6)

        # Ícono plataforma
        icono = styles.ICON_YOUTUBE if platform == "youtube" else styles.ICON_TIKTOK
        ctk.CTkLabel(fila_inner, text=icono, text_color=styles.TEXT_SECONDARY, width=20).pack(side="left")

        # URL truncada
        url_corta = url[:45] + "..." if len(url) > 45 else url
        ctk.CTkLabel(
            fila_inner,
            text=url_corta,
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
            anchor="w",
        ).pack(side="left", fill="x", expand=True, padx=8)

        # Badge de estado
        lbl_estado = ctk.CTkLabel(
            fila_inner,
            text="⏳ Pendiente",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
            width=100,
            anchor="e",
        )
        lbl_estado.pack(side="right")

        # Guardar referencias a los widgets para actualizarlos
        self._tareas_lote[task_id] = {
            "url": url,
            "platform": platform,
            "label_estado": lbl_estado,
            "status": DownloadStatus.PENDING,
        }

        # Función de descarga según plataforma con ruta de carpeta organizada
        def download_fn(url, options, progress_hook, cancel_event):
            if platform == "youtube":
                return youtube.download_video(
                    url=url,
                    format_id="best",
                    output_dir=str(DIR_LOTE_YOUTUBE),   # Downloads/VideoSaver/lote/youtube/
                    progress_hook=progress_hook,
                    cancel_event=cancel_event,
                )
            else:
                resultado = tiktok.download_video(
                    url=url,
                    output_dir=str(DIR_LOTE_TIKTOK),    # Downloads/VideoSaver/lote/tiktok/
                    progress_hook=progress_hook,
                    watermark=False,
                    cancel_event=cancel_event,
                )
                return resultado["filepath"]

        # Agregar a la cola
        self._cola.add({
            "id": task_id,
            "url": url,
            "download_fn": download_fn,
            "options": {},
            "callbacks": {
                "on_start": lambda tid: self.after(0, lambda: self._lote_on_start(tid)),
                "on_progress": lambda d: None,  # No mostrar progreso individual en lote
                "on_done": lambda tid, r: self.after(0, lambda: self._lote_on_done(tid, r)),
                "on_error": lambda tid, e: self.after(0, lambda: self._lote_on_error(tid, e)),
            }
        })

    def _lote_on_start(self, task_id: str) -> None:
        """Actualiza el estado de una tarea a 'descargando'."""
        if task_id in self._tareas_lote:
            self._tareas_lote[task_id]["label_estado"].configure(
                text="⬇ Descargando",
                text_color=styles.ACCENT,
            )

    def _lote_on_done(self, task_id: str, ruta: str) -> None:
        """Actualiza el estado de una tarea a 'completado'."""
        if task_id in self._tareas_lote:
            self._tareas_lote[task_id]["label_estado"].configure(
                text=f"{styles.ICON_SUCCESS} Completado",
                text_color=styles.SUCCESS,
            )

        # Verificar si todas terminaron
        if self._cola.pending_count() == 0 and not self._cola.is_running():
            self._lote_finalizado()

    def _lote_on_error(self, task_id: str, error: str) -> None:
        """Actualiza el estado de una tarea a 'error'."""
        if task_id in self._tareas_lote:
            self._tareas_lote[task_id]["label_estado"].configure(
                text=f"{styles.ICON_ERROR} Error",
                text_color=styles.ERROR,
            )

        # Verificar si ya terminaron todas las tareas (incluyendo las que fallaron)
        if self._cola.pending_count() == 0 and not self._cola.is_running():
            self._lote_finalizado()

    def _cancelar_lote(self) -> None:
        """Cancela todas las descargas en lote."""
        self._cola.cancel_all()
        for tarea in self._tareas_lote.values():
            if tarea["status"] == DownloadStatus.PENDING:
                tarea["label_estado"].configure(
                    text=f"{styles.ICON_CANCEL} Cancelado",
                    text_color=styles.WARNING,
                )
        self._lote_finalizado()

    def _lote_finalizado(self) -> None:
        """Restaura los botones al finalizar todas las descargas en lote."""
        self._btn_iniciar_lote.configure(state="normal")
        self._btn_cancelar_lote.configure(state="disabled")
        self._history.refresh()  # Actualizar historial

    # ═══════════════════════════════════════════════════════════
    #  Selección de carpeta
    # ═══════════════════════════════════════════════════════════

    def _cambiar_carpeta(self) -> None:
        """Abre un diálogo para elegir la carpeta de descarga."""
        nueva_carpeta = filedialog.askdirectory(
            title="Seleccionar carpeta de descarga",
            initialdir=self._carpeta_destino,
        )
        if nueva_carpeta:
            self._carpeta_destino = nueva_carpeta
            self._label_carpeta.configure(
                text=self._truncar_ruta(nueva_carpeta)
            )
            log_info(f"Carpeta de descarga cambiada a: {nueva_carpeta}")

    @staticmethod
    def _truncar_ruta(ruta: str, max_len: int = 55) -> str:
        """Trunca una ruta larga para mostrarla en la GUI."""
        if len(ruta) <= max_len:
            return ruta
        # Mostrar inicio y fin de la ruta
        return ruta[:20] + "..." + ruta[-(max_len - 23):]

    # ═══════════════════════════════════════════════════════════
    #  Otras funciones
    # ═══════════════════════════════════════════════════════════

    def _mostrar_advertencia_ffmpeg(self) -> None:
        """Muestra una advertencia no bloqueante si FFmpeg no está instalado."""
        messagebox.showwarning(
            "FFmpeg no encontrado",
            "FFmpeg no está instalado o no está en el PATH del sistema.\n\n"
            "Las descargas de video funcionarán normalmente, pero NO podrás:\n"
            "• Descargar audio en formato MP3\n"
            "• Combinar video + audio en alta calidad\n\n"
            "Descarga FFmpeg en: https://ffmpeg.org/download.html\n"
            "Instálalo y reinicia VideoSaver."
        )

    def _actualizar_ytdlp(self) -> None:
        """
        Actualiza yt-dlp a la última versión via pip en un hilo de fondo.
        Muestra el progreso en el botón mismo para no interrumpir el flujo.
        """
        # Deshabilitar el botón mientras actualiza
        self._btn_actualizar.configure(
            state="disabled",
            text="⏳ Actualizando...",
            text_color=styles.ACCENT,
        )
        log_info("Actualizando yt-dlp...")

        def _hacer_update() -> None:
            exito = update_ytdlp()
            if exito:
                version = check_ytdlp_update() or "desconocida"
                self.after(0, lambda: self._btn_actualizar.configure(
                    state="normal",
                    text=f"✓ yt-dlp {version}",
                    text_color=styles.SUCCESS,
                ))
                log_info(f"yt-dlp actualizado a: {version}")
                # Restaurar texto original después de 5 segundos
                self.after(5000, lambda: self._btn_actualizar.configure(
                    text="↑ Actualizar yt-dlp",
                    text_color=styles.TEXT_SECONDARY,
                ))
            else:
                self.after(0, lambda: self._btn_actualizar.configure(
                    state="normal",
                    text="✕ Error al actualizar",
                    text_color=styles.ERROR,
                ))
                log_error("No se pudo actualizar yt-dlp.")
                # Restaurar después de 5 segundos
                self.after(5000, lambda: self._btn_actualizar.configure(
                    text="↑ Actualizar yt-dlp",
                    text_color=styles.TEXT_SECONDARY,
                ))

        threading.Thread(target=_hacer_update, daemon=True, name="YtdlpUpdater").start()

    def _toggle_tema(self) -> None:
        from gui.styles import get_theme, set_theme, THEMES
        import customtkinter as ctk
        from config import save_pref

        t = get_theme()
        nuevo = "light" if t["name"] == "dark" else "dark"
        set_theme(nuevo)

        # Cambiar modo de CustomTkinter
        ctk.set_appearance_mode(THEMES[nuevo]["ctk_mode"])

        # Actualizar texto del botón
        self._btn_tema.configure(
            text="☀ Claro" if nuevo == "light" else "🌙 Oscuro"
        )

        # Re-aplicar colores a todos los widgets
        self._aplicar_tema()
        
        save_pref("tema", nuevo)

    def _aplicar_tema(self) -> None:
        from gui.styles import get_theme
        t = get_theme()

        # Ventana raíz
        self.configure(fg_color=t["bg_root"])

        # Frame header
        self._frame_header.configure(fg_color=t["bg_frame"], border_color=t["border"])

        # Botón tema
        self._btn_tema.configure(
            fg_color=t["bg_input"],
            hover_color=t["bg_hover"],
            text_color=t["text_secondary"],
            border_color=t["border"]
        )

        # Título
        self._label_titulo_app.configure(text_color=t["accent_primary"])

        # Botón actualizar
        self._btn_actualizar.configure(
            fg_color=t["bg_input"],
            hover_color=t["bg_hover"],
            text_color=t["text_secondary"],
            border_color=t["border"]
        )

        # Cards principales (URL, preview, progreso, ruta, historial)
        for frame in getattr(self, '_frames_cards', []):
            frame.configure(fg_color=t["bg_card"], border_color=t["border"])

        # Llamar a _aplicar_tema en cada componente que lo soporte
        for componente in [getattr(self, '_url_input', None), getattr(self, '_thumbnail', None),
                           getattr(self, '_format_picker', None), getattr(self, '_progress_bar', None), getattr(self, '_history', None)]:
            if componente and hasattr(componente, 'aplicar_tema'):
                componente.aplicar_tema(t)

    def _reiniciar_app(self) -> None:
        """Cancela todo lo activo y reinicia el proceso completo."""
        from tkinter import messagebox
        
        descarga_activa = (
            hasattr(self, '_hilo_descarga') and
            self._hilo_descarga is not None and
            self._hilo_descarga.is_alive()
        )
        
        if descarga_activa:
            confirmado = messagebox.askyesno(
                "Reiniciar VideoSaver",
                "Hay una descarga en curso.\n¿Seguro que deseas reiniciar?\nSe perderá el progreso actual."
            )
            if not confirmado:
                return

        try:
            # Cancelar análisis de URL activo
            if hasattr(self, '_cancel_info_event'):
                self._cancel_info_event.set()

            # Cancelar descarga individual activa
            if hasattr(self, '_cancel_event_individual'):
                self._cancel_event_individual.set()

            # Cancelar cola de lote activa
            if hasattr(self, '_cola') and self._cola is not None:
                self._cola.cancel()

            # Esperar máximo 1s a que los hilos activos terminen
            if hasattr(self, '_hilo_info') and self._hilo_info is not None:
                self._hilo_info.join(timeout=1)

        except Exception as e:
            log_error(f"Error al limpiar antes de reiniciar: {e}")
        finally:
            # Reinicio completo del proceso Python
            import os, sys
            python = sys.executable
            os.execv(python, [python] + sys.argv)

    def _on_cerrar(self) -> None:
        """Manejador del evento de cierre de ventana."""
        if self._descargando:
            if not messagebox.askyesno(
                "Descarga activa",
                "Hay una descarga en progreso. ¿Deseas cancelarla y salir?"
            ):
                return  # No cerrar si el usuario cancela

            # Cancelar descarga activa
            if hasattr(self, "_cancel_event_individual"):
                self._cancel_event_individual.set()

        # Cancelar cola de lote
        self._cola.cancel_all()

        log_info(f"{APP_NAME} cerrado.")
        self.destroy()


# ─────────────────────────────────────────────────────────────
#  Función auxiliar para mensajes de error amigables
# ─────────────────────────────────────────────────────────────

def _mapear_error(mensaje: str) -> str:
    """
    Convierte mensajes técnicos de error en mensajes amigables para el usuario.

    Args:
        mensaje: Mensaje técnico de error

    Retorna:
        Mensaje amigable en español.
    """
    mensaje_lower = mensaje.lower()

    # Error específico de TikTok con API desactualizada
    if "unexpected response from webpage request" in mensaje_lower:
        return (
            "TikTok cambió su API.\n\n"
            "Solución: haz clic en '↑ Actualizar yt-dlp' en la barra superior,\n"
            "o abre una terminal y ejecuta:\n\n"
            "    pip install -U yt-dlp\n\n"
            "Luego reinicia la aplicación."
        )
    if "private" in mensaje_lower or "privado" in mensaje_lower:
        return "Este video no está disponible o es privado."
    if "unavailable" in mensaje_lower or "no disponible" in mensaje_lower:
        return "Este video no está disponible."
    if "network" in mensaje_lower or "connection" in mensaje_lower or "sin conexión" in mensaje_lower:
        return "Sin conexión a internet. Verifica tu red e intenta de nuevo."
    if "format" in mensaje_lower or "formato" in mensaje_lower:
        return "El formato seleccionado no está disponible para este video."
    if "ffmpeg" in mensaje_lower:
        return "FFmpeg no está instalado. Descárgalo en: https://ffmpeg.org"
    if "space" in mensaje_lower or "espacio" in mensaje_lower or "disk" in mensaje_lower:
        return "Espacio insuficiente en disco para completar la descarga."
    if "cancelada" in mensaje_lower:
        return "La descarga fue cancelada."

    # Error genérico
    return f"Ocurrió un error durante la descarga:\n{mensaje[:200]}"

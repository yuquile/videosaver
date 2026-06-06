"""
gui/components/thumbnail.py — Preview de miniatura del video
=============================================================
Descarga y muestra la miniatura del video antes de iniciar la descarga.
La descarga de la imagen se hace en un hilo separado para no bloquear la GUI.
"""

import threading
import urllib.request
from io import BytesIO
from typing import Optional

import customtkinter as ctk
from PIL import Image, ImageDraw

from config import THUMBNAIL_WIDTH, THUMBNAIL_HEIGHT
from gui import styles
from utils.logger import log_debug, log_warning


class ThumbnailComponent(ctk.CTkFrame):
    """
    Componente que muestra la miniatura (thumbnail) del video.

    Estados:
    - Vacío: Muestra un placeholder con ícono
    - Cargando: Muestra un mensaje de carga animado
    - Cargado: Muestra la imagen del video
    - Error: Muestra un placeholder de error
    """

    def __init__(self, parent, **kwargs):
        super().__init__(
            parent,
            width=THUMBNAIL_WIDTH,
            height=THUMBNAIL_HEIGHT,
            fg_color=styles.BG_TERTIARY,
            corner_radius=10,
            **kwargs
        )
        self.pack_propagate(False)  # Mantener tamaño fijo

        self._imagen_actual: Optional[ctk.CTkImage] = None
        self._cargando = False
        # Evento de cancelación por descarga: evita que un thumbnail anterior
        # sobreescriba el estado cuando el usuario cambia de video rápidamente.
        self._cancel_thumb: threading.Event = threading.Event()

        self._build_ui()

    def _build_ui(self) -> None:
        """Construye el widget de imagen y el label de estado."""

        # Label que muestra la imagen (o texto de estado)
        self._label_imagen = ctk.CTkLabel(
            self,
            text=f"  Sin\npreview",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
            width=THUMBNAIL_WIDTH,
            height=THUMBNAIL_HEIGHT,
            fg_color="transparent",
        )
        self._label_imagen.place(relx=0.5, rely=0.5, anchor="center")

    # ─────────────────────────────────────────────────────────
    #  API pública
    # ─────────────────────────────────────────────────────────

    def load_from_url(self, url: str) -> None:
        """
        Inicia la descarga de la miniatura en un hilo de fondo.
        Muestra "Cargando..." mientras espera.
        Cancela cualquier descarga previa de thumbnail que siga en curso.

        Args:
            url (str): URL de la imagen del thumbnail
        """
        if not url:
            self.reset()
            return

        # Cancelar descarga anterior y crear evento limpio para esta
        self._cancel_thumb.set()
        self._cancel_thumb = threading.Event()
        cancel = self._cancel_thumb  # Captura local para el closure del hilo

        self._mostrar_cargando()

        # Descargar en hilo separado para no bloquear la GUI
        hilo = threading.Thread(
            target=self._descargar_imagen,
            args=(url, cancel),
            daemon=True,
            name="ThumbnailDownload"
        )
        hilo.start()

    def reset(self) -> None:
        """Vuelve al estado vacío (sin imagen)."""
        self._label_imagen.configure(
            image=None,
            text=f"  Sin\npreview",
            text_color=styles.TEXT_SECONDARY,
        )
        self._imagen_actual = None

    # ─────────────────────────────────────────────────────────
    #  Métodos internos
    # ─────────────────────────────────────────────────────────

    def _mostrar_cargando(self) -> None:
        """Muestra un estado de carga mientras se descarga la imagen."""
        self._label_imagen.configure(
            image=None,
            text="⏳ Cargando...",
            text_color=styles.ACCENT,
        )

    def _descargar_imagen(self, url: str, cancel: threading.Event) -> None:
        """
        Descarga la imagen desde la URL y la muestra en el label.
        Se ejecuta en un hilo separado.

        Args:
            url: URL de la imagen a descargar
            cancel: Evento de cancelación. Si está activado al terminar
                    la descarga, el resultado se descarta silenciosamente.
        """
        try:
            log_debug(f"Descargando thumbnail: {url[:80]}")

            # Descargar la imagen con timeout de 10 segundos
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0"}
            )
            with urllib.request.urlopen(req, timeout=10) as response:
                datos = response.read()

            # Si el usuario ya cargó otro video, descartar este resultado
            if cancel.is_set():
                return

            # Abrir imagen con Pillow
            imagen_pil = Image.open(BytesIO(datos))

            # Redimensionar manteniendo proporción (crop centrado)
            imagen_pil = self._crop_centrado(imagen_pil, THUMBNAIL_WIDTH, THUMBNAIL_HEIGHT)

            # Convertir a CTkImage (compatible con HiDPI)
            ctk_imagen = ctk.CTkImage(
                light_image=imagen_pil,
                dark_image=imagen_pil,
                size=(THUMBNAIL_WIDTH, THUMBNAIL_HEIGHT)
            )

            # Actualizar la GUI en el hilo principal usando after()
            # Solo si este análisis sigue siendo el vigente
            if not cancel.is_set():
                self.after(0, lambda: self._mostrar_imagen(ctk_imagen))

        except Exception as e:
            log_warning(f"No se pudo cargar el thumbnail: {e}")
            if not cancel.is_set():
                self.after(0, self._mostrar_error)

    def _mostrar_imagen(self, ctk_imagen: ctk.CTkImage) -> None:
        """
        Muestra la imagen descargada. Se ejecuta en el hilo principal.

        Args:
            ctk_imagen: Imagen ya procesada lista para mostrar
        """
        self._imagen_actual = ctk_imagen  # Mantener referencia para evitar GC
        self._label_imagen.configure(
            image=ctk_imagen,
            text="",
        )

    def _mostrar_error(self) -> None:
        """Muestra un estado de error cuando no se puede cargar la imagen."""
        self._label_imagen.configure(
            image=None,
            text=f"{styles.ICON_ERROR} Sin\nimagen",
            text_color=styles.ERROR,
        )

    @staticmethod
    def _crop_centrado(imagen: Image.Image, ancho: int, alto: int) -> Image.Image:
        """
        Recorta y redimensiona una imagen al tamaño exacto, centrando el contenido.
        Mantiene la proporción del video (16:9 típicamente).

        Args:
            imagen: Imagen PIL a procesar
            ancho: Ancho objetivo en píxeles
            alto: Alto objetivo en píxeles

        Retorna:
            Imagen PIL redimensionada y recortada.
        """
        # Calcular escala para cubrir el área completa
        escala_x = ancho / imagen.width
        escala_y = alto / imagen.height
        escala = max(escala_x, escala_y)

        # Nuevo tamaño con la escala
        nuevo_ancho = int(imagen.width * escala)
        nuevo_alto = int(imagen.height * escala)
        imagen = imagen.resize((nuevo_ancho, nuevo_alto), Image.LANCZOS)

        # Recortar al centro
        x = (nuevo_ancho - ancho) // 2
        y = (nuevo_alto - alto) // 2
        return imagen.crop((x, y, x + ancho, y + alto))

    def aplicar_tema(self, t: dict) -> None:
        """Actualiza colores del componente con el tema recibido."""
        self.configure(fg_color=t["bg_hover"])
        if "Sin" in self._label_imagen.cget("text"):
            self._label_imagen.configure(text_color=t["text_secondary"])

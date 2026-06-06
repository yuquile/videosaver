"""
gui/components/progress_bar.py — Barra de progreso de descarga
===============================================================
Muestra el progreso de la descarga con porcentaje, velocidad,
ETA y estado visual (colores según estado).
"""

import customtkinter as ctk
from typing import Optional

from gui import styles


class ProgressBarComponent(ctk.CTkFrame):
    """
    Componente de barra de progreso con información detallada:
    - Barra visual de progreso (0% a 100%)
    - Porcentaje numérico
    - Velocidad de descarga (ej: "2.3 MB/s")
    - Tiempo estimado restante (ETA)
    - Mensaje de estado (Descargando / Completado / Error)
    - Nombre del archivo actual
    """

    def __init__(self, parent, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self._build_ui()

    def _build_ui(self) -> None:
        """Construye todos los elementos visuales de la barra de progreso."""

        # ── Fila superior: estado + porcentaje ──
        fila_estado = ctk.CTkFrame(self, fg_color="transparent")
        fila_estado.pack(fill="x", pady=(0, 6))

        # Label de estado (Descargando... / Completado / Error)
        self._label_estado = ctk.CTkLabel(
            fila_estado,
            text="Listo para descargar",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
            anchor="w",
        )
        self._label_estado.pack(side="left", fill="x", expand=True)

        # Porcentaje numérico (derecha)
        self._label_porcentaje = ctk.CTkLabel(
            fila_estado,
            text="0%",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL, weight="bold"),
            anchor="e",
            width=40,
        )
        self._label_porcentaje.pack(side="right")

        # ── Barra de progreso ──
        self._barra = ctk.CTkProgressBar(
            self,
            mode="determinate",
            progress_color=styles.ACCENT,
            fg_color=styles.BG_TERTIARY,
            corner_radius=6,
            height=10,
        )
        self._barra.pack(fill="x", pady=(0, 6))
        self._barra.set(0)  # Iniciar en 0%

        # ── Fila inferior: velocidad + ETA ──
        fila_detalle = ctk.CTkFrame(self, fg_color="transparent")
        fila_detalle.pack(fill="x")

        # Velocidad de descarga
        self._label_velocidad = ctk.CTkLabel(
            fila_detalle,
            text="",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
            anchor="w",
        )
        self._label_velocidad.pack(side="left")

        # ETA (tiempo restante)
        self._label_eta = ctk.CTkLabel(
            fila_detalle,
            text="",
            text_color=styles.TEXT_SECONDARY,
            font=styles.font(styles.FONT_SIZE_SMALL),
            anchor="e",
        )
        self._label_eta.pack(side="right")

    # ─────────────────────────────────────────────────────────
    #  API pública — actualización desde progress_hook
    # ─────────────────────────────────────────────────────────

    def update_from_hook(self, d: dict) -> None:
        """
        Actualiza la barra con datos del progress_hook de yt-dlp.
        Esta función debe llamarse desde el hilo principal usando .after().

        Args:
            d (dict): Diccionario de progreso de yt-dlp con:
                - status (str): 'downloading', 'finished', 'error'
                - downloaded_bytes (int): Bytes descargados
                - total_bytes (int|None): Total de bytes (puede ser None)
                - total_bytes_estimate (int|None): Estimación del total
                - speed (float|None): Velocidad en bytes/segundo
                - eta (int|None): Segundos restantes estimados
                - filename (str): Nombre del archivo actual
        """
        status = d.get("status", "")

        if status == "downloading":
            # ── Calcular porcentaje ──
            descargados = d.get("downloaded_bytes", 0) or 0
            total = d.get("total_bytes") or d.get("total_bytes_estimate", 0) or 0

            if total > 0:
                porcentaje = descargados / total
                porcentaje_texto = f"{int(porcentaje * 100)}%"
            else:
                # Progreso indeterminado (no se conoce el tamaño total)
                porcentaje = 0
                porcentaje_texto = "..."
                self._barra.configure(mode="indeterminate")
                self._barra.start()

            if total > 0:
                self._barra.configure(mode="determinate")
                self._barra.set(porcentaje)

            # ── Velocidad ──
            velocidad = d.get("speed")
            if velocidad:
                velocidad_texto = f"↓ {_bytes_a_velocidad(velocidad)}"
            else:
                velocidad_texto = "↓ Calculando..."

            # ── ETA ──
            eta = d.get("eta")
            if eta and eta > 0:
                eta_texto = f"ETA: {_segundos_a_tiempo(eta)}"
            else:
                eta_texto = ""

            # Actualizar UI
            self._barra.configure(progress_color=styles.ACCENT)
            self._label_estado.configure(
                text="Descargando...",
                text_color=styles.ACCENT,
            )
            self._label_porcentaje.configure(
                text=porcentaje_texto,
                text_color=styles.ACCENT,
            )
            self._label_velocidad.configure(text=velocidad_texto)
            self._label_eta.configure(text=eta_texto)

        elif status == "finished":
            self._set_completado()

        elif status == "error":
            self._set_error("Error durante la descarga")

    def set_status_message(self, mensaje: str, color: Optional[str] = None) -> None:
        """
        Muestra un mensaje de estado personalizado.

        Args:
            mensaje: Texto a mostrar
            color: Color del texto (por defecto usa TEXT_SECONDARY)
        """
        self._label_estado.configure(
            text=mensaje,
            text_color=color or styles.TEXT_SECONDARY,
        )

    def set_loading(self, mensaje: str = "Cargando información...") -> None:
        """Muestra estado de carga de información (antes de descargar)."""
        self._barra.configure(mode="indeterminate", progress_color=styles.ACCENT)
        self._barra.start()
        self._label_estado.configure(text=mensaje, text_color=styles.ACCENT)
        self._label_porcentaje.configure(text="", text_color=styles.ACCENT)
        self._label_velocidad.configure(text="")
        self._label_eta.configure(text="")

    def set_idle(self) -> None:
        """Vuelve al estado inicial (sin actividad)."""
        self._barra.stop()
        self._barra.configure(mode="determinate", progress_color=styles.ACCENT)
        self._barra.set(0)
        self._label_estado.configure(
            text="Listo para descargar",
            text_color=styles.TEXT_SECONDARY,
        )
        self._label_porcentaje.configure(text="0%", text_color=styles.TEXT_SECONDARY)
        self._label_velocidad.configure(text="")
        self._label_eta.configure(text="")

    def _set_completado(self) -> None:
        """Muestra estado de descarga completada."""
        self._barra.stop()
        self._barra.configure(mode="determinate", progress_color=styles.SUCCESS)
        self._barra.set(1.0)  # 100%
        self._label_estado.configure(
            text=f"{styles.ICON_SUCCESS}  Descarga completada",
            text_color=styles.SUCCESS,
        )
        self._label_porcentaje.configure(text="100%", text_color=styles.SUCCESS)
        self._label_velocidad.configure(text="")
        self._label_eta.configure(text="")

    def set_error(self, mensaje: str = "Error en la descarga") -> None:
        """Muestra estado de error."""
        self._set_error(mensaje)

    def _set_error(self, mensaje: str) -> None:
        self._barra.stop()
        self._barra.configure(mode="determinate", progress_color=styles.ERROR)
        self._barra.set(0)
        self._label_estado.configure(
            text=f"{styles.ICON_ERROR}  {mensaje}",
            text_color=styles.ERROR,
        )
        self._label_porcentaje.configure(text="", text_color=styles.ERROR)
        self._label_velocidad.configure(text="")
        self._label_eta.configure(text="")

    def set_cancelled(self) -> None:
        """Muestra estado de descarga cancelada."""
        self._barra.stop()
        self._barra.configure(mode="determinate", progress_color=styles.WARNING)
        self._barra.set(0)
        self._label_estado.configure(
            text=f"{styles.ICON_CANCEL}  Descarga cancelada",
            text_color=styles.WARNING,
        )
        self._label_porcentaje.configure(text="", text_color=styles.WARNING)
        self._label_velocidad.configure(text="")
        self._label_eta.configure(text="")

    def aplicar_tema(self, t: dict) -> None:
        """Actualiza colores del componente con el tema recibido."""
        self._barra.configure(
            fg_color=t["progress_bg"]
        )
        if "Listo" in self._label_estado.cget("text"):
            self._label_estado.configure(text_color=t["text_secondary"])
            self._label_porcentaje.configure(text_color=t["text_secondary"])
        self._label_velocidad.configure(text_color=t["text_secondary"])
        self._label_eta.configure(text_color=t["text_secondary"])


# ─────────────────────────────────────────────────────────────
#  Funciones auxiliares de formateo
# ─────────────────────────────────────────────────────────────

def _bytes_a_velocidad(bytes_por_segundo: float) -> str:
    """
    Convierte bytes/segundo a una cadena legible.

    Args:
        bytes_por_segundo: Velocidad en bytes por segundo

    Retorna:
        String formateado (ej: '2.3 MB/s', '850 KB/s')
    """
    if bytes_por_segundo < 1024:
        return f"{bytes_por_segundo:.0f} B/s"
    elif bytes_por_segundo < 1024 * 1024:
        return f"{bytes_por_segundo / 1024:.1f} KB/s"
    else:
        return f"{bytes_por_segundo / (1024 * 1024):.1f} MB/s"


def _segundos_a_tiempo(segundos: int) -> str:
    """Convierte segundos a mm:ss o hh:mm:ss."""
    if segundos < 60:
        return f"{segundos}s"
    elif segundos < 3600:
        return f"{segundos // 60}m {segundos % 60}s"
    else:
        h = segundos // 3600
        m = (segundos % 3600) // 60
        return f"{h}h {m}m"

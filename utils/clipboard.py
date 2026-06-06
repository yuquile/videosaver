"""
utils/clipboard.py — Lectura del portapapeles
==============================================
Obtiene texto copiado por el usuario para pegar URLs automáticamente.
"""

import tkinter as tk
from utils.logger import log_debug, log_warning


def get_clipboard_url() -> str:
    """
    Lee el contenido actual del portapapeles del sistema.

    IMPORTANTE: No se crea un nuevo tk.Tk() porque ya existe una ventana CTk
    activa. Crear una segunda raíz Tk genera conflictos de event loop que disparan
    eventos de clipboard repetidamente (bucle de análisis).
    En su lugar, reutilizamos la raíz Tkinter existente via tk._default_root.

    Retorna:
        El texto del portapapeles limpio (sin espacios extra).
        Retorna cadena vacía si el portapapeles está vacío o hay un error.
    """
    try:
        # Reutilizar la ventana raíz ya existente (creada por CustomTkinter)
        # para evitar el conflicto de múltiples instancias de Tkinter.
        root = tk._default_root
        if root is None:
            # Fallback de emergencia: si por alguna razón no hay root todavía
            root = tk.Tk()
            root.withdraw()
            texto = root.clipboard_get()
            root.destroy()
        else:
            texto = root.clipboard_get()

        texto_limpio = texto.strip()
        log_debug(f"Portapapeles leído: {texto_limpio[:80]}...")
        return texto_limpio

    except tk.TclError:
        # El portapapeles está vacío o contiene datos no textuales (ej: imagen)
        log_warning("El portapapeles está vacío o contiene datos no textuales.")
        return ""
    except Exception as e:
        log_warning(f"Error al leer el portapapeles: {e}")
        return ""


def is_valid_url(texto: str) -> bool:
    """
    Verifica rápidamente si un texto parece ser una URL válida.
    No valida si la URL es de YouTube/TikTok, solo si tiene forma de URL.

    Args:
        texto: El texto a verificar

    Retorna:
        True si el texto comienza con http:// o https://, False en caso contrario.
    """
    texto = texto.strip().lower()
    return texto.startswith("http://") or texto.startswith("https://")

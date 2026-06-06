"""
utils/download_queue.py — Cola de descargas con threading
==========================================================
Gestiona una cola de descargas que se ejecutan una a la vez en un hilo
dedicado, con soporte de cancelación individual y global.

Uso básico:
    cola = DownloadQueue()
    cola.add({
        "id": "1",
        "url": "https://...",
        "download_fn": youtube.download_video,
        "options": {...},
        "callbacks": {
            "on_start": fn,
            "on_progress": fn,
            "on_done": fn,
            "on_error": fn,
        }
    })
    cola.start()
"""

import queue
import threading
from enum import Enum
from typing import Callable, Optional

from utils.logger import log_info, log_warning, log_error


class DownloadStatus(Enum):
    """Estados posibles de una tarea de descarga."""
    PENDING   = "pendiente"      # En cola, esperando turno
    RUNNING   = "descargando"   # En progreso actualmente
    DONE      = "completado"    # Finalizada con éxito
    ERROR     = "error"         # Falló con un error
    CANCELLED = "cancelado"     # Cancelada por el usuario


class DownloadQueue:
    """
    Cola de descargas secuencial con soporte de cancelación.

    Características:
    - Ejecuta una descarga a la vez (evita saturar la red)
    - Soporta cancelación de la descarga actual y vaciado de la cola
    - El cancel_event se pasa a las funciones de descarga para que
      puedan interrumpirse limpiamente desde su progress_hook
    - Es seguro para usar desde múltiples hilos (thread-safe)
    """

    def __init__(self):
        """Inicializa la cola vacía y lista para usarse."""
        self._queue: queue.Queue = queue.Queue()
        self._worker_thread: Optional[threading.Thread] = None
        self._cancel_event: threading.Event = threading.Event()
        self._is_running: bool = False

        # Lock para proteger el acceso a _is_running
        self._lock: threading.Lock = threading.Lock()

    # ─────────────────────────────────────────
    #  Métodos públicos
    # ─────────────────────────────────────────

    def add(self, task: dict) -> None:
        """
        Agrega una tarea a la cola de descargas.

        Args:
            task (dict): Diccionario con la tarea a ejecutar. Debe tener:
                - id (str): Identificador único de la tarea
                - url (str): URL a descargar
                - download_fn (callable): Función de descarga a llamar.
                    Firma: fn(url, options, progress_hook, cancel_event) -> str
                - options (dict): Opciones para la función de descarga
                    (ej: format_id, output_dir, watermark, etc.)
                - callbacks (dict): Funciones de callback:
                    - on_start(task_id): Llamado al iniciar la descarga
                    - on_progress(d): Llamado en cada actualización de progreso
                    - on_done(task_id, result): Llamado al completar con éxito
                    - on_error(task_id, error_msg): Llamado si hay un error
        """
        self._queue.put(task)
        log_info(f"[Cola] Tarea agregada: {task.get('id', '?')} — {task.get('url', '')[:60]}")

    def start(self) -> None:
        """
        Inicia el procesamiento de la cola en un hilo de fondo (daemon).
        Si ya está corriendo, no hace nada.
        """
        with self._lock:
            if self._is_running:
                log_warning("[Cola] Ya está corriendo, no se inicia de nuevo.")
                return

            self._is_running = True
            self._cancel_event.clear()

        self._worker_thread = threading.Thread(
            target=self._worker,
            daemon=True,  # El hilo muere automáticamente al cerrar la app
            name="DownloadWorker"
        )
        self._worker_thread.start()
        log_info("[Cola] Procesamiento iniciado.")

    def cancel_all(self) -> None:
        """
        Cancela la descarga actual y vacía toda la cola pendiente.
        La función de descarga activa detectará el cancel_event y se detendrá.
        """
        log_info("[Cola] Cancelando todas las descargas...")

        # Señalizar cancelación a la descarga en progreso
        self._cancel_event.set()

        # Vaciar la cola de tareas pendientes
        with self._queue.mutex:
            self._queue.queue.clear()

        with self._lock:
            self._is_running = False

        log_info("[Cola] Todas las descargas canceladas.")

    def is_running(self) -> bool:
        """Retorna True si la cola está procesando tareas activamente."""
        with self._lock:
            return self._is_running

    def pending_count(self) -> int:
        """Retorna la cantidad de tareas pendientes en la cola."""
        return self._queue.qsize()

    # ─────────────────────────────────────────
    #  Worker interno (hilo de fondo)
    # ─────────────────────────────────────────

    def _worker(self) -> None:
        """
        Función del hilo de trabajo. Procesa tareas de la cola una a una.
        Se detiene cuando la cola está vacía o se activa el cancel_event.
        """
        while not self._cancel_event.is_set():
            try:
                # Esperar tarea con timeout para poder verificar cancel_event
                task = self._queue.get(timeout=0.5)
            except queue.Empty:
                # Cola vacía → terminar el worker
                break

            task_id = task.get("id", "?")
            log_info(f"[Cola] Iniciando tarea: {task_id}")

            try:
                # Notificar que la descarga comienza
                callbacks = task.get("callbacks", {})
                on_start = callbacks.get("on_start")
                if on_start:
                    on_start(task_id)

                # Ejecutar la función de descarga real
                # (puede ser youtube.download_video o tiktok.download_video)
                resultado = task["download_fn"](
                    url=task["url"],
                    options=task.get("options", {}),
                    progress_hook=callbacks.get("on_progress", lambda d: None),
                    cancel_event=self._cancel_event
                )

                # Si no fue cancelada, notificar éxito
                if not self._cancel_event.is_set():
                    on_done = callbacks.get("on_done")
                    if on_done:
                        on_done(task_id, resultado)
                    log_info(f"[Cola] Tarea completada: {task_id}")
                else:
                    log_info(f"[Cola] Tarea cancelada: {task_id}")

            except Exception as e:
                log_error(f"[Cola] Error en tarea {task_id}: {e}", exc_info=True)
                on_error = task.get("callbacks", {}).get("on_error")
                if on_error:
                    on_error(task_id, str(e))

            finally:
                self._queue.task_done()

        # Al salir del bucle, marcar como no corriendo
        with self._lock:
            self._is_running = False

        log_info("[Cola] Worker finalizado.")

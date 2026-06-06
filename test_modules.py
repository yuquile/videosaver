"""
test_modules.py — Script de verificación de módulos de VideoSaver
Ejecutar con: python test_modules.py
"""
import sys
sys.path.insert(0, '.')

errores = []

# ── Test 1: config ──
try:
    from config import APP_NAME, APP_VERSION, WINDOW_WIDTH
    print(f"[OK] Config: {APP_NAME} v{APP_VERSION}, ventana {WINDOW_WIDTH}px")
except Exception as e:
    errores.append(f"Config: {e}")
    print(f"[FAIL] Config: {e}")

# ── Test 2: Detector de plataforma ──
try:
    from downloader.detector import detect_platform, is_youtube_playlist
    assert detect_platform('https://www.youtube.com/watch?v=dQw4w9WgXcQ') == 'youtube'
    assert detect_platform('https://youtu.be/dQw4w9WgXcQ') == 'youtube'
    assert detect_platform('https://www.youtube.com/shorts/abc123') == 'youtube'
    assert detect_platform('https://www.tiktok.com/@user/video/123456') == 'tiktok'
    assert detect_platform('https://vm.tiktok.com/ABCDEF/') == 'tiktok'
    assert is_youtube_playlist('https://www.youtube.com/playlist?list=PLXXX') == True
    print("[OK] Detector de plataforma: todos los patrones funcionan")
except Exception as e:
    errores.append(f"Detector: {e}")
    print(f"[FAIL] Detector: {e}")

# ── Test 3: FFmpeg ──
try:
    from downloader.processor import check_ffmpeg, get_ffmpeg_path
    ruta = get_ffmpeg_path()
    ok = check_ffmpeg()
    estado = "OK: " + str(ruta) if ok else "NO ENCONTRADO (necesario para MP3)"
    print(f"[{'OK' if ok else 'WARN'}] FFmpeg: {estado}")
except Exception as e:
    errores.append(f"FFmpeg: {e}")
    print(f"[FAIL] FFmpeg check: {e}")

# ── Test 4: Historial ──
try:
    from utils.file_manager import load_history, save_to_history, sanitize_filename
    historial = load_history()
    nombre_limpio = sanitize_filename('Video: Test / "Ejemplo" <2024>')
    assert '/' not in nombre_limpio
    assert '"' not in nombre_limpio
    print(f"[OK] File manager: historial cargado ({len(historial)} entradas), sanitize OK")
except Exception as e:
    errores.append(f"FileManager: {e}")
    print(f"[FAIL] FileManager: {e}")

# ── Test 5: Cola de descargas ──
try:
    from utils.download_queue import DownloadQueue, DownloadStatus
    cola = DownloadQueue()
    assert cola.pending_count() == 0
    assert not cola.is_running()
    assert DownloadStatus.PENDING.value == "pendiente"
    assert DownloadStatus.DONE.value == "completado"
    print("[OK] Download Queue: instanciada correctamente")
except Exception as e:
    errores.append(f"Queue: {e}")
    print(f"[FAIL] Queue: {e}")

# ── Test 6: Portapapeles ──
try:
    from utils.clipboard import is_valid_url
    assert is_valid_url('https://youtube.com/watch?v=abc') == True
    assert is_valid_url('texto sin url') == False
    assert is_valid_url('http://tiktok.com') == True
    print("[OK] Clipboard: validacion de URLs funciona")
except Exception as e:
    errores.append(f"Clipboard: {e}")
    print(f"[FAIL] Clipboard: {e}")

# ── Test 7: Importacion de CustomTkinter ──
try:
    import customtkinter as ctk
    print(f"[OK] CustomTkinter: version instalada correctamente")
except Exception as e:
    errores.append(f"CTk: {e}")
    print(f"[FAIL] CustomTkinter: {e}")

# ── Test 8: Importacion de yt-dlp ──
try:
    import yt_dlp
    print(f"[OK] yt-dlp: disponible")
except Exception as e:
    errores.append(f"yt-dlp: {e}")
    print(f"[FAIL] yt-dlp: {e}")

# ── Resumen ──
print()
if errores:
    print(f"=== {len(errores)} ERROR(ES) ENCONTRADO(S) ===")
    for err in errores:
        print(f"  - {err}")
else:
    print("=== TODOS LOS MODULOS VERIFICADOS CORRECTAMENTE ===")
    print("La app esta lista para ejecutarse con: python main.py")

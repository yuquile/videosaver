@echo off
REM ================================================================
REM build.bat — Script de empaquetado de VideoSaver para Windows
REM ================================================================
REM Usa --onedir para arranque instantáneo (vs. --onefile que es lento).
REM Comprime la carpeta resultante en un ZIP listo para distribuir.
REM
REM Requisito: pyinstaller instalado (pip install pyinstaller)
REM ================================================================

echo.
echo  ╔══════════════════════════════════╗
echo  ║    VideoSaver — Build Script     ║
echo  ╚══════════════════════════════════╝
echo.

REM ── Limpiar builds anteriores ──
echo [1/4] Limpiando build anterior...
if exist build rmdir /s /q build
if exist dist  rmdir /s /q dist

REM ── Instalar dependencias ──
echo [2/4] Verificando dependencias...
pip install -r requirements.txt --quiet

REM ── Generar ejecutable con PyInstaller ──
echo [3/4] Generando ejecutable (puede tardar 1-2 minutos)...
pyinstaller ^
  --onedir ^
  --windowed ^
  --icon=assets\icon.ico ^
  --name=VideoSaver ^
  --add-data "assets;assets" ^
  --add-data "gui;gui" ^
  --add-data "downloader;downloader" ^
  --add-data "utils;utils" ^
  --hidden-import=customtkinter ^
  --hidden-import=PIL ^
  --hidden-import=yt_dlp ^
  --hidden-import=requests ^
  main.py

REM Verificar que el build fue exitoso
if not exist dist\VideoSaver\VideoSaver.exe (
    echo.
    echo ERROR: El build falló. Revisa los mensajes anteriores.
    pause
    exit /b 1
)

REM ── Comprimir en ZIP para distribución ──
echo [4/4] Comprimiendo para distribución...
powershell -Command "Compress-Archive -Path dist\VideoSaver -DestinationPath dist\VideoSaver_v1.0.zip -Force"

echo.
echo  ╔══════════════════════════════════════════════════════════╗
echo  ║  Build completado exitosamente!                         ║
echo  ║                                                          ║
echo  ║  Ejecutable: dist\VideoSaver\VideoSaver.exe             ║
echo  ║  Distribuible: dist\VideoSaver_v1.0.zip                 ║
echo  ╚══════════════════════════════════════════════════════════╝
echo.
pause

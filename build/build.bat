@echo off
chcp 65001 >nul
setlocal

echo.
echo ╔═══════════════════════════════════════════════════╗
echo ║   PC Control — Build .exe (PyInstaller)          ║
echo ╚═══════════════════════════════════════════════════╝
echo.

set "BASE=%~dp0.."
set "BUILD=%~dp0"
set "DIST=%BASE%\dist"

:: Verificar PyInstaller
python -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo [!] Instalando PyInstaller...
    pip install pyinstaller -q
)

if not exist "%DIST%" mkdir "%DIST%"

:: ── 1. Tray App (pc_control.exe) ──────────────────────────────────────────
echo [1/3] Compilando tray_app.py → pc_control.exe ...
pyinstaller ^
  --onefile ^
  --noconsole ^
  --name "pc_control" ^
  --distpath "%DIST%" ^
  --workpath "%BUILD%\_work" ^
  --specpath "%BUILD%\_spec" ^
  --add-data "%BASE%\web;web" ^
  --add-data "%BASE%\config.json;." ^
  --hidden-import pystray ^
  --hidden-import PIL ^
  --hidden-import PIL.Image ^
  --hidden-import PIL.ImageDraw ^
  "%BASE%\tray_app.py"

if errorlevel 1 (
    echo [ERRO] Falha ao compilar tray_app.py
    pause & exit /b 1
)
echo        OK → dist\pc_control.exe

:: ── 2. Python Client (pc_client.exe) ─────────────────────────────────────
echo [2/3] Compilando pc_client.py → pc_client.exe ...
pyinstaller ^
  --onefile ^
  --noconsole ^
  --name "pc_client" ^
  --distpath "%DIST%" ^
  --workpath "%BUILD%\_work" ^
  --specpath "%BUILD%\_spec" ^
  --hidden-import pycaw ^
  --hidden-import comtypes ^
  --hidden-import psutil ^
  --hidden-import pyautogui ^
  --hidden-import websockets ^
  --hidden-import edge_tts ^
  --hidden-import playsound ^
  "%BASE%\client\pc_client.py"

if errorlevel 1 (
    echo [ERRO] Falha ao compilar pc_client.py
    pause & exit /b 1
)
echo        OK → dist\pc_client.exe

:: ── 3. Instalador (instalador.exe) ──────────────────────────────────────
echo [3/3] Compilando installer.py → instalador.exe ...
pyinstaller ^
  --onefile ^
  --noconsole ^
  --name "instalador" ^
  --distpath "%DIST%" ^
  --workpath "%BUILD%\_work" ^
  --specpath "%BUILD%\_spec" ^
  "%BUILD%\installer.py"

if errorlevel 1 (
    echo [ERRO] Falha ao compilar installer.py
    pause & exit /b 1
)
echo        OK → dist\instalador.exe

:: ── 4. Desinstalador (desinstalar.exe) ───────────────────────────────────
echo [4/4] Compilando uninstaller.py → desinstalar.exe ...
pyinstaller ^
  --onefile ^
  --noconsole ^
  --name "desinstalar" ^
  --distpath "%DIST%" ^
  --workpath "%BUILD%\_work" ^
  --specpath "%BUILD%\_spec" ^
  "%BUILD%\uninstaller.py"

if errorlevel 1 (
    echo [ERRO] Falha ao compilar uninstaller.py
    pause & exit /b 1
)
echo        OK → dist\desinstalar.exe

:: Limpar arquivos temporários do PyInstaller
if exist "%BUILD%\_work" rmdir /s /q "%BUILD%\_work"
if exist "%BUILD%\_spec" rmdir /s /q "%BUILD%\_spec"

echo.
echo ╔═══════════════════════════════════════════════════════════╗
echo ║  Build concluído!                                        ║
echo ║                                                           ║
echo ║  dist\instalador.exe   → instalar no PC do usuário       ║
echo ║  dist\pc_control.exe   → app principal (bandeja)         ║
echo ║  dist\pc_client.exe    → client Python (auto-iniciado)   ║
echo ║  dist\desinstalar.exe  → remover tudo                    ║
echo ╚═══════════════════════════════════════════════════════════╝
echo.

:: Copiar desinstalar.exe para dentro da pasta de instalação padrão
set "DEFDIR=%LOCALAPPDATA%\PC Control"
if exist "%DEFDIR%" (
    copy /y "%DIST%\desinstalar.exe" "%DEFDIR%\desinstalar.exe" >nul 2>&1
    echo [OK] desinstalar.exe copiado para %DEFDIR%
)

pause

@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion

echo.
echo ╔═══════════════════════════════════════════════════╗
echo ║      PC Control Stand-Alone — Instalador         ║
echo ╚═══════════════════════════════════════════════════╝
echo.

set "BASE=%~dp0"
set "BASE=%BASE:~0,-1%"

:: ── 1. Verificar Node.js ───────────────────────────────────────────────────
echo [1/5] Verificando Node.js...
where node >nul 2>&1
if errorlevel 1 (
    echo [ERRO] Node.js nao encontrado!
    echo        Instale em: https://nodejs.org
    pause
    exit /b 1
)
for /f "tokens=*" %%v in ('node -v') do echo        Node: %%v

:: ── 2. Verificar Python ───────────────────────────────────────────────────
echo [2/5] Verificando Python...
where python >nul 2>&1
if errorlevel 1 (
    echo [ERRO] Python nao encontrado!
    echo        Instale em: https://python.org
    pause
    exit /b 1
)
for /f "tokens=*" %%v in ('python --version') do echo        Python: %%v

:: ── 3. Instalar dependências Node ────────────────────────────────────────
echo [3/5] Instalando dependencias Node.js...
cd /d "%BASE%\server"
call npm install --silent
if errorlevel 1 (
    echo [ERRO] npm install falhou!
    pause
    exit /b 1
)
echo        OK

:: ── 4. Instalar dependências Python ──────────────────────────────────────
echo [4/5] Instalando dependencias Python...
python -m pip install -q pystray pillow
python -m pip install -q -r "%BASE%\client\requirements.txt"
if errorlevel 1 (
    echo [AVISO] Algumas dependencias Python falharam. Tente manualmente:
    echo         pip install -r client\requirements.txt
)
echo        OK

:: ── 5. Criar atalho no Startup (auto-start) ───────────────────────────────
echo [5/5] Configurando inicio automatico com o Windows...

:: Cria VBS wrapper para rodar sem console
set "VBS=%BASE%\start_hidden.vbs"
set "TRAY=%BASE%\tray_app.py"

> "%VBS%" echo Set oShell = WScript.CreateObject("WScript.Shell")
>> "%VBS%" echo oShell.Run "pythonw ""%TRAY%""", 0, False

:: Atalho na pasta Startup do Windows
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "SHORTCUT_VBS=%TEMP%\create_shortcut.vbs"

> "%SHORTCUT_VBS%" echo Set oShell = WScript.CreateObject("WScript.Shell")
>> "%SHORTCUT_VBS%" echo Set oLink = oShell.CreateShortcut("%STARTUP%\PC Control.lnk")
>> "%SHORTCUT_VBS%" echo oLink.TargetPath = "wscript.exe"
>> "%SHORTCUT_VBS%" echo oLink.Arguments = """%VBS%"""
>> "%SHORTCUT_VBS%" echo oLink.WorkingDirectory = "%BASE%"
>> "%SHORTCUT_VBS%" echo oLink.Description = "PC Control Stand-Alone"
>> "%SHORTCUT_VBS%" echo oLink.Save

cscript //nologo "%SHORTCUT_VBS%"
del "%SHORTCUT_VBS%" >nul 2>&1

echo        Atalho criado em: Startup

echo.
echo ╔═══════════════════════════════════════════════════╗
echo ║  Instalacao concluida!                           ║
echo ║                                                   ║
echo ║  Para iniciar agora: execute run.bat             ║
echo ║  Sera iniciado automaticamente no proximo boot   ║
echo ║                                                   ║
echo ║  Web UI: http://localhost:3333                   ║
echo ╚═══════════════════════════════════════════════════╝
echo.

set /p "OPEN=Iniciar agora? [S/n]: "
if /i "!OPEN!" neq "n" (
    start "" wscript.exe "%VBS%"
    timeout /t 2 >nul
    start "" http://localhost:3333
)

pause

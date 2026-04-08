@echo off
chcp 65001 >nul
set "BASE=%~dp0"
set "BASE=%BASE:~0,-1%"

:: Inicia tray app sem janela de console
start "" pythonw "%BASE%\tray_app.py"

:: Aguarda e abre o browser
timeout /t 4 >nul
start "" http://localhost:3333

@echo off
chcp 65001 >nul
set "BASE=%~dp0"
set "BASE=%BASE:~0,-1%"

echo Removendo inicio automatico...
del /f /q "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\PC Control.lnk" 2>nul

echo Encerrando processos...
taskkill /f /im pythonw.exe /fi "WINDOWTITLE eq PC Control*" 2>nul
taskkill /f /im node.exe /fi "COMMANDLINE eq *pc-control-stand-alone*" 2>nul

echo Desinstalado!
pause

"""
PC Control Stand-Alone — Desinstalador
Compilar com: pyinstaller --onefile --noconsole --icon=icon.ico uninstaller.py
"""

import sys
import os
import shutil
import subprocess
import tkinter as tk
from tkinter import messagebox

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INSTALL_PATH_FILE = os.path.join(BASE, "install_path.txt")


def find_install_dir() -> str:
    """Lê o caminho de instalação gravado pelo instalador; fallback para o diretório atual."""
    if os.path.exists(INSTALL_PATH_FILE):
        with open(INSTALL_PATH_FILE, encoding="utf-8") as f:
            path = f.read().strip()
            if os.path.isdir(path):
                return path
    return BASE


def kill_processes():
    """Mata processos do PC Control que possam estar rodando."""
    try:
        subprocess.run(
            ["taskkill", "/F", "/IM", "pythonw.exe", "/T"],
            creationflags=subprocess.CREATE_NO_WINDOW,
            capture_output=True,
        )
        subprocess.run(
            ["taskkill", "/F", "/IM", "python.exe", "/T"],
            creationflags=subprocess.CREATE_NO_WINDOW,
            capture_output=True,
        )
        subprocess.run(
            ["taskkill", "/F", "/IM", "node.exe", "/T"],
            creationflags=subprocess.CREATE_NO_WINDOW,
            capture_output=True,
        )
    except Exception:
        pass


def remove_startup_entries(install_dir: str):
    """Remove atalhos do Startup e Área de Trabalho."""
    startup = os.path.join(
        os.environ.get("APPDATA", ""),
        "Microsoft", "Windows", "Start Menu", "Programs", "Startup",
        "PC Control.lnk",
    )
    desktop = os.path.join(os.path.expanduser("~"), "Desktop", "PC Control.lnk")
    for path in (startup, desktop):
        if os.path.exists(path):
            try:
                os.unlink(path)
            except Exception:
                pass


def main():
    root = tk.Tk()
    root.withdraw()

    install_dir = find_install_dir()

    confirm = messagebox.askyesno(
        "Desinstalar PC Control",
        f"Deseja remover O PC Control completamente?\n\nDiretório: {install_dir}\n\n"
        "Esta ação não pode ser desfeita.",
        icon="warning",
    )
    if not confirm:
        return

    try:
        kill_processes()
        remove_startup_entries(install_dir)

        # Remove o diretório de instalação
        if os.path.isdir(install_dir):
            shutil.rmtree(install_dir, ignore_errors=True)

        messagebox.showinfo(
            "Desinstalação concluída",
            "PC Control foi removido com sucesso."
        )
    except Exception as e:
        messagebox.showerror("Erro na desinstalação", str(e))


if __name__ == "__main__":
    main()

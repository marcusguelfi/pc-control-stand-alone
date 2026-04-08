"""
PC Control Stand-Alone — Instalador Gráfico
Compilar com: pyinstaller --onefile --noconsole --icon=icon.ico installer.py
"""

import sys
import os
import subprocess
import shutil
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

BASE_SCRIPT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class InstallerApp(tk.Tk):
    DEFAULT_INSTALL = os.path.join(os.environ.get("LOCALAPPDATA", "C:\\"), "PC Control")

    def __init__(self):
        super().__init__()
        self.title("PC Control — Instalador")
        self.geometry("520x440")
        self.resizable(False, False)
        self.configure(bg="#0a0f0b")

        self.install_dir = tk.StringVar(value=self.DEFAULT_INSTALL)
        self.status_var  = tk.StringVar(value="Pronto para instalar.")
        self.progress    = tk.IntVar(value=0)

        self._build_ui()

    # ── UI ────────────────────────────────────────────────────────────────────
    def _build_ui(self):
        FG = "#00e534"; BG = "#0a0f0b"; BG2 = "#111a12"; FONT = ("Consolas", 10)

        tk.Label(self, text="PC CONTROL", font=("Consolas", 18, "bold"),
                 fg=FG, bg=BG).pack(pady=(22, 2))
        tk.Label(self, text="Instalador Stand-Alone", font=FONT,
                 fg="#7aac85", bg=BG).pack()

        ttk.Separator(self).pack(fill="x", padx=20, pady=14)

        # Diretório
        frm = tk.Frame(self, bg=BG)
        frm.pack(padx=20, fill="x")
        tk.Label(frm, text="Instalar em:", font=FONT, fg=FG, bg=BG).pack(anchor="w")
        row = tk.Frame(frm, bg=BG)
        row.pack(fill="x", pady=4)
        tk.Entry(row, textvariable=self.install_dir, font=FONT,
                 bg=BG2, fg="#cde8d0", insertbackground=FG,
                 relief="flat", bd=4).pack(side="left", expand=True, fill="x")
        tk.Button(row, text="...", font=FONT, bg=BG2, fg=FG,
                  relief="flat", bd=0, cursor="hand2",
                  command=self._browse).pack(side="left", padx=(6, 0))

        ttk.Separator(self).pack(fill="x", padx=20, pady=14)

        # Barra de progresso
        self.pb = ttk.Progressbar(self, variable=self.progress,
                                  maximum=100, length=460)
        self.pb.pack(padx=20)
        tk.Label(self, textvariable=self.status_var, font=("Consolas", 9),
                 fg="#7aac85", bg=BG, wraplength=460, justify="left").pack(
                     padx=20, pady=(6, 0), anchor="w")

        # Botão instalar
        self.btn = tk.Button(self, text="▶  INSTALAR", font=("Consolas", 12, "bold"),
                             bg="#0d2e12", fg=FG, relief="flat", bd=0,
                             cursor="hand2", pady=10,
                             command=self._start_install)
        self.btn.pack(padx=20, fill="x", pady=16)

        tk.Label(self, text="Node.js e Python devem estar instalados.",
                 font=("Consolas", 8), fg="#3d5c42", bg=BG).pack()

    # ── Browsing ──────────────────────────────────────────────────────────────
    def _browse(self):
        d = filedialog.askdirectory(initialdir=self.install_dir.get())
        if d:
            self.install_dir.set(d)

    # ── Instalação (thread separada) ──────────────────────────────────────────
    def _start_install(self):
        self.btn.config(state="disabled")
        threading.Thread(target=self._install, daemon=True).start()

    def _step(self, msg, pct):
        self.status_var.set(msg)
        self.progress.set(pct)
        self.update_idletasks()

    def _install(self):
        dest = self.install_dir.get().strip()
        if not dest:
            messagebox.showerror("Erro", "Escolha um diretório de instalação.")
            self.btn.config(state="normal")
            return

        try:
            # 1. Verificar Node.js
            self._step("[1/6] Verificando Node.js...", 5)
            if not shutil.which("node"):
                messagebox.showerror(
                    "Node.js não encontrado",
                    "Instale o Node.js em https://nodejs.org e execute o instalador novamente."
                )
                self.btn.config(state="normal")
                return

            # 2. Verificar Python
            self._step("[2/6] Verificando Python...", 12)
            if not shutil.which("python"):
                messagebox.showerror(
                    "Python não encontrado",
                    "Instale o Python em https://python.org e execute o instalador novamente."
                )
                self.btn.config(state="normal")
                return

            # 3. Copiar arquivos
            self._step(f"[3/6] Copiando arquivos para {dest}...", 25)
            if os.path.exists(dest):
                shutil.rmtree(dest)
            src = BASE_SCRIPT

            def _ignore(dir_, names):
                skip = {"node_modules", ".git", "__pycache__", "dist", "build", ".venv"}
                return [n for n in names if n in skip or n.endswith(".pyc")]

            shutil.copytree(src, dest, ignore=_ignore)

            # 4. npm install
            self._step("[4/6] Instalando dependências Node.js...", 45)
            subprocess.run(
                ["npm", "install", "--silent"],
                cwd=os.path.join(dest, "server"),
                check=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )

            # 5. pip install
            self._step("[5/6] Instalando dependências Python...", 65)
            req = os.path.join(dest, "client", "requirements.txt")
            subprocess.run(
                [sys.executable, "-m", "pip", "install", "-q", "pystray", "pillow"],
                check=False,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            subprocess.run(
                [sys.executable, "-m", "pip", "install", "-q", "-r", req],
                check=False,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )

            # 6. Criar atalho de auto-start + atalho na área de trabalho
            self._step("[6/6] Criando atalhos...", 82)
            tray_py    = os.path.join(dest, "tray_app.py")
            vbs_path   = os.path.join(dest, "start_hidden.vbs")
            startup    = os.path.join(
                os.environ.get("APPDATA", ""),
                "Microsoft", "Windows", "Start Menu", "Programs", "Startup",
                "PC Control.lnk"
            )
            desktop    = os.path.join(os.path.expanduser("~"), "Desktop", "PC Control.lnk")

            vbs_content = (
                'Set oShell = WScript.CreateObject("WScript.Shell")\n'
                f'oShell.Run "pythonw ""{tray_py}""", 0, False\n'
            )
            with open(vbs_path, "w", encoding="utf-8") as f:
                f.write(vbs_content)

            _create_lnk(vbs_path, startup, dest)
            _create_lnk(vbs_path, desktop, dest)

            # Gravar caminho de instalação para o desinstalador
            with open(os.path.join(dest, "install_path.txt"), "w", encoding="utf-8") as f:
                f.write(dest)

            # Concluído
            self._step("Instalação concluída!", 100)
            result = messagebox.askquestion(
                "Instalação concluída",
                "PC Control instalado com sucesso!\n\nIniciar agora?",
                icon="info"
            )
            if result == "yes":
                import subprocess
                subprocess.Popen(
                    ["wscript.exe", vbs_path],
                    creationflags=subprocess.DETACHED_PROCESS,
                )

            self.destroy()

        except Exception as e:
            messagebox.showerror("Erro na instalação", str(e))
            self._step(f"Erro: {e}", self.progress.get())
            self.btn.config(state="normal")


# ── Helper: criar atalho .lnk via VBScript ────────────────────────────────────
def _create_lnk(target_vbs: str, lnk_path: str, working_dir: str):
    tmp = os.path.join(os.environ.get("TEMP", "."), "_make_lnk.vbs")
    script = (
        'Set oShell = WScript.CreateObject("WScript.Shell")\n'
        f'Set oLink = oShell.CreateShortcut("{lnk_path}")\n'
        'oLink.TargetPath = "wscript.exe"\n'
        f'oLink.Arguments = "{target_vbs}"\n'
        f'oLink.WorkingDirectory = "{working_dir}"\n'
        'oLink.Description = "PC Control Stand-Alone"\n'
        'oLink.Save\n'
    )
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(script)
    subprocess.run(["cscript", "//nologo", tmp],
                   creationflags=subprocess.CREATE_NO_WINDOW, check=False)
    try:
        os.unlink(tmp)
    except Exception:
        pass


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = InstallerApp()
    app.mainloop()

"""
PC Control Stand-Alone — Tray App
Fica na bandeja do Windows, sobe servidor Node e client Python,
e mostra um menu rápido com link da web UI.
"""

import sys
import os
import subprocess
import threading
import webbrowser
import time

# Garante encoding UTF-8
import io
if hasattr(sys.stdout, 'buffer'):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
if hasattr(sys.stderr, 'buffer'):
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace', line_buffering=True)

try:
    import pystray
    from pystray import MenuItem as item
    from PIL import Image, ImageDraw
except ImportError:
    print("Instalando dependências do tray...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pystray", "pillow", "-q"])
    import pystray
    from pystray import MenuItem as item
    from PIL import Image, ImageDraw

BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
SERVER_DIR = os.path.join(BASE_DIR, "server")
CLIENT_PY  = os.path.join(BASE_DIR, "client", "pc_client.py")
CLIENT_EXE = os.path.join(BASE_DIR, "pc_client.exe")   # quando distribuído como .exe
LOG_FILE   = os.path.join(BASE_DIR, "pc_control.log")
WEB_URL    = "http://localhost:3333"
PORT       = 3333

server_proc = None
client_proc = None
running     = True
_lock       = threading.Lock()
_restart_counts = {"server": 0, "client": 0}
_MAX_RESTARTS   = 10


def _log(msg):
    stamp = time.strftime("%H:%M:%S")
    line  = f"[{stamp}] {msg}"
    print(line)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def _get_python_exe():
    """Retorna python.exe — não pythonw.exe (que bloqueia subprocessos com stdout)."""
    exe = sys.executable
    if exe.lower().endswith("pythonw.exe"):
        candidate = exe[:-len("pythonw.exe")] + "python.exe"
        if os.path.exists(candidate):
            return candidate
    return exe


# ── Ícone (gera ícone verde dinamicamente) ────────────────────────────────────
def make_icon(connected=True):
    size = 64
    img  = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    color = (0, 229, 52) if connected else (255, 60, 60)
    # Círculo de fundo
    draw.ellipse([4, 4, size-4, size-4], fill=(9, 18, 10))
    # Círculo colorido menor
    draw.ellipse([16, 16, size-16, size-16], fill=color)
    return img


# ── Iniciar servidor Node ─────────────────────────────────────────────────────
def start_server():
    global server_proc
    server_js = os.path.join(SERVER_DIR, "index.js")

    if not os.path.exists(os.path.join(SERVER_DIR, "node_modules")):
        _log("[Server] Instalando dependências npm...")
        subprocess.run(
            ["npm", "install"], cwd=SERVER_DIR,
            creationflags=subprocess.CREATE_NO_WINDOW, check=False,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

    _log(f"[Server] Iniciando Node.js em {WEB_URL} ...")
    try:
        log_fd = open(LOG_FILE, "a", encoding="utf-8")
        server_proc = subprocess.Popen(
            ["node", server_js],
            cwd=SERVER_DIR,
            creationflags=subprocess.CREATE_NO_WINDOW,
            stdout=log_fd, stderr=log_fd,
        )
        _log(f"[Server] PID={server_proc.pid}")
    except FileNotFoundError:
        _log("[Server] ERRO: 'node' não encontrado. Instale Node.js e reinicie.")


# ── Iniciar client Python ─────────────────────────────────────────────────────
def start_client():
    global client_proc
    time.sleep(4)          # aguarda servidor inicializar
    _log("[Client] Iniciando pc_client.py ...")
    try:
        # Se existe pc_client.exe (distribuição compilada), usa o exe diretamente
        if os.path.exists(CLIENT_EXE):
            cmd_line = [CLIENT_EXE]
        else:
            python_exe = _get_python_exe()
            cmd_line   = [python_exe, CLIENT_PY]
        log_fd = open(LOG_FILE, "a", encoding="utf-8")
        client_proc = subprocess.Popen(
            cmd_line,
            creationflags=subprocess.CREATE_NO_WINDOW,
            stdout=log_fd, stderr=log_fd,
            cwd=BASE_DIR,
        )
        _log(f"[Client] PID={client_proc.pid} | cmd={cmd_line[0]}")
    except Exception as e:
        _log(f"[Client] ERRO ao iniciar: {e}")


# ── Watchdog: reinicia processos se morrerem ──────────────────────────────────
def watchdog():
    global server_proc, client_proc
    while running:
        time.sleep(12)
        with _lock:
            if server_proc and server_proc.poll() is not None:
                _restart_counts["server"] += 1
                if _restart_counts["server"] <= _MAX_RESTARTS:
                    _log(f"[Watchdog] Servidor morreu, reiniciando ({_restart_counts['server']}/{_MAX_RESTARTS})...")
                    start_server()
                    time.sleep(5)
                else:
                    _log("[Watchdog] Servidor com muitas falhas consecutivas, parando watchdog.")
            if client_proc and client_proc.poll() is not None:
                _restart_counts["client"] += 1
                if _restart_counts["client"] <= _MAX_RESTARTS:
                    _log(f"[Watchdog] Client morreu, reiniciando ({_restart_counts['client']}/{_MAX_RESTARTS})...")
                    start_client()
                else:
                    _log("[Watchdog] Client com muitas falhas consecutivas, parando watchdog.")


# ── Menu da bandeja ───────────────────────────────────────────────────────────
def open_webapp(_=None):
    webbrowser.open(WEB_URL)


def open_log(_=None):
    try:
        os.startfile(LOG_FILE)
    except Exception:
        pass


def restart_all(_=None):
    global server_proc, client_proc
    _log("[Tray] Reiniciando tudo...")
    with _lock:
        for proc in (client_proc, server_proc):
            if proc:
                try:
                    proc.terminate()
                except Exception:
                    pass
    time.sleep(1)
    _restart_counts["server"] = 0
    _restart_counts["client"] = 0
    threading.Thread(target=start_server, daemon=True).start()
    threading.Thread(target=start_client, daemon=True).start()


def quit_app(icon, _=None):
    global running
    running = False
    _log("[Tray] Encerrando...")
    with _lock:
        for proc in (client_proc, server_proc):
            if proc:
                try:
                    proc.terminate()
                except Exception:
                    pass
    icon.stop()


def build_menu():
    return (
        item(f"🌐  Abrir Web UI — localhost:{PORT}", open_webapp, default=True),
        pystray.Menu.SEPARATOR,
        item("🔄  Reiniciar serviços",  restart_all),
        item("📄  Ver log",             open_log),
        pystray.Menu.SEPARATOR,
        item("❌  Sair",                quit_app),
    )


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    _log("=" * 48)
    _log("  PC CONTROL STAND-ALONE — iniciando")
    _log(f"  Base: {BASE_DIR}")
    _log("=" * 48)

    threading.Thread(target=start_server, daemon=True).start()
    threading.Thread(target=start_client, daemon=True).start()
    threading.Thread(target=watchdog,     daemon=True).start()

    time.sleep(5)
    webbrowser.open(WEB_URL)

    icon = pystray.Icon(
        "PC Control",
        make_icon(True),
        f"PC Control — localhost:{PORT}",
        menu=pystray.Menu(*build_menu()),
    )
    icon.run()


if __name__ == "__main__":
    main()

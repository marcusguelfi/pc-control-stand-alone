"""
PC Control Stand-Alone — Client Python
Conecta ao servidor local (localhost:3333) e executa comandos no Windows.
"""

import sys
import asyncio
import websockets
import json
import os
import subprocess
import socket
import uuid
import ctypes
import winreg
import comtypes
from comtypes import CLSCTX_ALL, GUID, IUnknown, COMMETHOD
from ctypes import cast, POINTER, HRESULT, c_uint, c_void_p, c_int, c_wchar_p
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
import psutil
import pyautogui
import tempfile
from playsound import playsound

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0

# ── IPolicyConfig (mudar dispositivo de áudio padrão via COM) ─────────────────
_POLICY_CONFIG_METHODS = [
    COMMETHOD([], HRESULT, 'GetMixFormat',         (['in'], c_wchar_p), (['in'], c_void_p)),
    COMMETHOD([], HRESULT, 'GetDeviceFormat',      (['in'], c_wchar_p), (['in'], c_int), (['in'], c_void_p)),
    COMMETHOD([], HRESULT, 'ResetDeviceFormat',    (['in'], c_wchar_p)),
    COMMETHOD([], HRESULT, 'SetDeviceFormat',      (['in'], c_wchar_p), (['in'], c_void_p), (['in'], c_void_p)),
    COMMETHOD([], HRESULT, 'GetProcessingPeriod',  (['in'], c_wchar_p), (['in'], c_int), (['in'], c_void_p), (['in'], c_void_p)),
    COMMETHOD([], HRESULT, 'SetProcessingPeriod',  (['in'], c_wchar_p), (['in'], c_void_p)),
    COMMETHOD([], HRESULT, 'GetShareMode',         (['in'], c_wchar_p), (['in'], c_void_p)),
    COMMETHOD([], HRESULT, 'SetShareMode',         (['in'], c_wchar_p), (['in'], c_uint)),
    COMMETHOD([], HRESULT, 'GetPropertyValue',     (['in'], c_wchar_p), (['in'], c_int), (['in'], c_void_p), (['in'], c_void_p)),
    COMMETHOD([], HRESULT, 'SetPropertyValue',     (['in'], c_wchar_p), (['in'], c_int), (['in'], c_void_p), (['in'], c_void_p)),
    COMMETHOD([], HRESULT, 'SetDefaultEndpoint',   (['in'], c_wchar_p, 'wszDeviceId'), (['in'], c_uint, 'eRole')),
    COMMETHOD([], HRESULT, 'SetEndpointVisibility',(['in'], c_wchar_p), (['in'], c_int)),
]

class _IPolicyConfig(IUnknown):
    _iid_ = GUID('{f8679f50-850a-41cf-9c72-430f290290c8}')
    _methods_ = _POLICY_CONFIG_METHODS

class _IPolicyConfigVista(IUnknown):
    _iid_ = GUID('{568b9108-44bf-40b4-9006-86afe5b5a620}')
    _methods_ = _POLICY_CONFIG_METHODS

_CLSID_PolicyConfigClient = GUID('{870af99c-171d-4f9e-af0d-e63df40c2bc9}')

# ── Configurações ─────────────────────────────────────────────────────────────
SERVER_URL    = "ws://127.0.0.1:3333"   # servidor local, mesmo PC
RECONNECT_DELAY = 5


class PCControlClient:
    def __init__(self):
        self.mac_address   = self._get_mac()
        self.hostname      = socket.gethostname()
        self.ip            = self._get_ip()
        self.shutdown_task = None

    def _get_mac(self):
        return ':'.join(['{:02x}'.format((uuid.getnode() >> e) & 0xff)
                         for e in range(0, 2*6, 2)][::-1])

    def _get_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "127.0.0.1"

    def get_audio_devices(self):
        devices = []
        try:
            active_outputs = AudioUtilities.GetAllDevices(data_flow=0, device_state=1)
            for i, dev in enumerate(active_outputs):
                if dev.FriendlyName:
                    devices.append({"index": i, "name": dev.FriendlyName, "id": dev.id})
        except Exception as e:
            print(f"Erro ao listar devices: {e}")
        return devices

    def get_system_info(self):
        try:
            cpu = psutil.cpu_percent(interval=0)
            ram = psutil.virtual_memory()
            disks = []
            for part in psutil.disk_partitions(all=False):
                if not part.fstype or 'cdrom' in part.opts:
                    continue
                try:
                    usage = psutil.disk_usage(part.mountpoint)
                    disks.append({
                        "mount": part.mountpoint,
                        "percent": usage.percent,
                        "used_gb": round(usage.used / (1024**3), 1),
                        "total_gb": round(usage.total / (1024**3), 1),
                    })
                except Exception:
                    continue
            first = disks[0] if disks else {"percent": 0, "used_gb": 0, "total_gb": 0}
            return {
                "cpu": cpu,
                "ram_percent": ram.percent,
                "ram_used_gb": round(ram.used / (1024**3), 1),
                "ram_total_gb": round(ram.total / (1024**3), 1),
                "disk_percent": first["percent"],
                "disk_used_gb": first["used_gb"],
                "disk_total_gb": first["total_gb"],
                "disks": disks,
            }
        except Exception as e:
            print(f"Erro ao obter system info: {e}")
            return {}

    async def send_heartbeat(self, ws):
        while True:
            try:
                await ws.send(json.dumps({
                    'type': 'heartbeat',
                    'macAddress': self.mac_address,
                    'ip': self._get_ip(),
                    'systemInfo': self.get_system_info(),
                    'audioDevices': self.get_audio_devices()
                }))
                await asyncio.sleep(10)
            except Exception:
                break

    async def send_feedback(self, ws, command, success, message=""):
        try:
            await ws.send(json.dumps({
                'type': 'command-feedback',
                'macAddress': self.mac_address,
                'command': command,
                'success': success,
                'message': message
            }))
        except Exception:
            pass

    async def handle_command(self, command, params, ws=None):
        print(f"\n>> {command} | params={params}")
        success, message = True, "OK"
        try:
            if   command == 'shutdown':         await self.shutdown_pc(params.get('delay', 0))
            elif command == 'cancel-shutdown':  await self.cancel_shutdown()
            elif command == 'restart':          await self.restart_pc()
            elif command == 'sleep':            await self.sleep_pc()
            elif command == 'lock-pc':          await self.lock_pc()
            elif command == 'monitor-off':      await self.turn_off_monitor()
            elif command == 'cinema-mode':      await self.cinema_mode()
            elif command == 'console-mode':     await self.console_mode()
            elif command == 'retro-console':    await self.retro_console_mode()
            elif command == 'night-mode':       await self.night_mode()
            elif command == 'dual-monitor':     await self.dual_monitor()
            elif command == 'fullscreen':       pyautogui.press('f11')
            elif command == 'video-fullscreen': pyautogui.press('f')
            elif command == 'set-volume':       await self.set_volume(params.get('volume', 50))
            elif command == 'mute':             await self.toggle_mute()
            elif command == 'set-audio-device': await self.set_audio_output(params.get('device'))
            elif command == 'media-play-pause': await self.media_control('playpause')
            elif command == 'media-next':       await self.media_control('nexttrack')
            elif command == 'media-prev':       await self.media_control('prevtrack')
            elif command == 'tts':              await self.text_to_speech(params.get('text', ''), params.get('voice'), params.get('rate'))
            elif command == 'notification':     await self.show_notification(params.get('message', ''), params.get('title', 'PC Control'))
            elif command == 'open-app':         await self.open_application(params.get('app'))
            elif command == 'open-url':         await self.open_url(params.get('url', ''))
            elif command == 'press-key':        await self.press_key(params)
            elif command == 'type-text':        pyautogui.typewrite(str(params.get('text', '')), interval=0.03)
            elif command == 'clipboard-set':    await self.clipboard_set(params.get('text', ''))
            elif command == 'show-desktop':     pyautogui.hotkey('win', 'd')
            elif command == 'close-window':     pyautogui.hotkey('alt', 'f4')
            elif command == 'volume-up':        await self.adjust_volume(int(params.get('step', 10)))
            elif command == 'volume-down':      await self.adjust_volume(-int(params.get('step', 10)))
            elif command == 'claude-yes':       await self.claude_yes()
            elif command == 'mouse-move':
                pyautogui.moveRel(int(params.get('dx', 0)), int(params.get('dy', 0)), duration=0)
            elif command == 'mouse-click':
                pyautogui.click(button=params.get('button', 'left'))
            elif command == 'mouse-scroll':
                pyautogui.scroll(int(params.get('delta', 3)))
            else:
                success, message = False, f"Comando desconhecido: {command}"
                print(f"  Comando desconhecido: {command}")
        except Exception as e:
            success, message = False, str(e)
            print(f"Erro: {e}")
        if ws:
            await self.send_feedback(ws, command, success, message)

    # ── Sistema ───────────────────────────────────────────────────────────────

    async def shutdown_pc(self, delay_minutes=0):
        if self.shutdown_task:
            self.shutdown_task.cancel()
        if delay_minutes > 0:
            print(f"Desligando em {delay_minutes} minutos...")
            self.shutdown_task = asyncio.create_task(self._delayed_shutdown(delay_minutes * 60))
        else:
            print("Desligando AGORA...")
            await asyncio.sleep(1)
            os.system("shutdown /s /t 5")

    async def _delayed_shutdown(self, seconds):
        try:
            await asyncio.sleep(seconds)
            os.system("shutdown /s /t 5")
        except asyncio.CancelledError:
            print("Shutdown cancelado!")

    async def cancel_shutdown(self):
        if self.shutdown_task:
            self.shutdown_task.cancel()
            self.shutdown_task = None
        os.system("shutdown /a")
        print("Shutdown cancelado!")

    async def restart_pc(self):
        os.system("shutdown /r /t 5")

    async def lock_pc(self):
        ctypes.windll.user32.LockWorkStation()

    async def sleep_pc(self):
        await asyncio.sleep(1)
        subprocess.Popen([
            "powershell", "-Command",
            "Add-Type -AssemblyName System.Windows.Forms; "
            "[System.Windows.Forms.Application]::SetSuspendState('Suspend', $false, $false)"
        ])

    async def turn_off_monitor(self):
        ctypes.windll.user32.SendMessageW(0xFFFF, 0x0112, 0xF170, 2)

    # ── Modos ─────────────────────────────────────────────────────────────────

    def _find_window(self, partial):
        result = []
        user32 = ctypes.windll.user32
        def cb(hwnd, _):
            if user32.IsWindowVisible(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buf = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buf, length + 1)
                    if partial.lower() in buf.value.lower():
                        result.append(hwnd)
            return True
        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        ctypes.windll.user32.EnumWindows(WNDENUMPROC(cb), 0)
        return result[0] if result else None

    async def cinema_mode(self):
        hwnd = self._find_window("YouTube")
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 9)
            ctypes.windll.user32.SetForegroundWindow(hwnd)
            await asyncio.sleep(0.5)
        else:
            brave = r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
            if os.path.exists(brave):
                subprocess.Popen([brave, "--new-window", "https://youtube.com"])
            else:
                subprocess.Popen(["start", "https://youtube.com"], shell=True)
            await asyncio.sleep(3)
        pyautogui.press('f11')
        subprocess.Popen(["DisplaySwitch.exe", "/external"])
        await self.set_volume(40)

    async def console_mode(self):
        steam_paths = [r"C:\Program Files (x86)\Steam\steam.exe", r"C:\Program Files\Steam\steam.exe"]
        exe = next((p for p in steam_paths if os.path.exists(p)), None)
        if exe:
            subprocess.Popen([exe, "-gamepadui"])
        else:
            subprocess.Popen(["start", "steam://open/bigpicture"], shell=True)

    async def retro_console_mode(self):
        brave = r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
        url   = "http://192.168.0.225:1004/console"
        if os.path.exists(brave):
            subprocess.Popen([brave, "--start-fullscreen", url])
        else:
            subprocess.Popen(["start", url], shell=True)

    async def night_mode(self):
        await self.set_volume(15)
        self._set_night_light(True)
        subprocess.Popen(["DisplaySwitch.exe", "/external"])

    async def dual_monitor(self):
        subprocess.Popen(["DisplaySwitch.exe", "/extend"])

    async def claude_yes(self):
        for title in ["Claude", "Windows Terminal", "cmd"]:
            hwnd = self._find_window(title)
            if hwnd:
                ctypes.windll.user32.ShowWindow(hwnd, 9)
                ctypes.windll.user32.SetForegroundWindow(hwnd)
                await asyncio.sleep(0.3)
                break
        pyautogui.press('enter')

    def _set_night_light(self, enable: bool):
        key_path = (
            r"Software\Microsoft\Windows\CurrentVersion\CloudStore\Store"
            r"\DefaultAccount\Current"
            r"\default$windows.data.bluelightreduction.bluelightreductionstate"
            r"\windows.data.bluelightreduction.bluelightreductionstate"
        )
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_ALL_ACCESS) as key:
                data = bytearray(winreg.QueryValueEx(key, "Data")[0])
                data[18] = 0x13 if enable else 0x10
                winreg.SetValueEx(key, "Data", 0, winreg.REG_BINARY, bytes(data))
            ctypes.windll.user32.SendNotifyMessageW(0xFFFF, 0x001A, 0, "ImmersiveColorSet")
        except Exception as e:
            print(f"Erro night light: {e}")

    # ── Áudio ─────────────────────────────────────────────────────────────────

    def _get_volume_control(self):
        speakers = AudioUtilities.GetSpeakers()
        mmdevice = getattr(speakers, '_dev', speakers)
        interface = mmdevice.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        return cast(interface, POINTER(IAudioEndpointVolume))

    async def set_volume(self, volume):
        vc = self._get_volume_control()
        vc.SetMasterVolumeLevelScalar(max(0, min(100, int(volume))) / 100.0, None)
        print(f"Volume: {volume}%")

    async def toggle_mute(self):
        vc = self._get_volume_control()
        vc.SetMute(not vc.GetMute(), None)

    async def set_audio_output(self, device_name):
        target_id = None
        for dev in AudioUtilities.GetAllDevices(data_flow=0, device_state=1):
            if dev.FriendlyName and device_name.lower() in dev.FriendlyName.lower():
                target_id = dev.id
                break
        if not target_id:
            raise Exception(f"Dispositivo não encontrado: {device_name}")
        last_err = None
        for iface in [_IPolicyConfig, _IPolicyConfigVista]:
            try:
                policy = comtypes.CoCreateInstance(_CLSID_PolicyConfigClient, iface, comtypes.CLSCTX_ALL)
                for role in range(3):
                    policy.SetDefaultEndpoint(target_id, role)
                print(f"Áudio: {device_name}")
                return
            except Exception as e:
                last_err = e
        raise Exception(f"IPolicyConfig falhou: {last_err}")

    # ── Mídia ─────────────────────────────────────────────────────────────────

    async def media_control(self, action):
        pyautogui.press(action)

    # ── Volume +/- ────────────────────────────────────────────────────────────

    async def adjust_volume(self, step: int):
        vc  = self._get_volume_control()
        cur = vc.GetMasterVolumeLevelScalar()
        new = max(0.0, min(1.0, cur + step / 100.0))
        vc.SetMasterVolumeLevelScalar(new, None)
        print(f"Volume ajustado: {round(new * 100)}%")

    # ── Abrir URL ─────────────────────────────────────────────────────────────

    async def open_url(self, url: str):
        if not url:
            return
        # Aceita apenas URLs http/https para segurança
        if not url.startswith(("http://", "https://")):
            raise ValueError(f"URL inválida (somente http/https): {url}")
        import webbrowser
        webbrowser.open(url)

    # ── Pressionar tecla(s) ───────────────────────────────────────────────────

    async def press_key(self, params: dict):
        keys = params.get('keys')
        key  = params.get('key')
        if keys and isinstance(keys, list):
            pyautogui.hotkey(*[str(k) for k in keys])
        elif key:
            pyautogui.press(str(key))

    # ── Clipboard ─────────────────────────────────────────────────────────────

    async def clipboard_set(self, text: str):
        import tkinter as tk
        root = tk.Tk()
        root.withdraw()
        root.clipboard_clear()
        root.clipboard_append(text)
        root.update()
        root.after(500, root.destroy)
        root.mainloop()
        print(f"Clipboard definido: {text[:60]}...")

    # ── TTS ───────────────────────────────────────────────────────────────────

    async def text_to_speech(self, text, voice=None, rate=None):
        if not text:
            return
        try:
            import edge_tts
            voice = voice or os.environ.get('TTS_VOICE', 'pt-BR-AntonioNeural')
            rate  = rate  or os.environ.get('TTS_RATE', '+0%')
            tts   = edge_tts.Communicate(text, voice=voice, rate=rate)
            tmp   = tempfile.mktemp(suffix='.mp3')
            await tts.save(tmp)
            await asyncio.to_thread(playsound, tmp)
            os.unlink(tmp)
        except Exception as e:
            print(f"Erro TTS: {e}")

    # ── Notificação ───────────────────────────────────────────────────────────

    async def show_notification(self, message: str, title: str = "PC Control"):
        # Escapa caracteres XML para evitar injeção no template Toast
        def _xml_esc(s: str) -> str:
            return (s.replace('&', '&amp;')
                     .replace('<', '&lt;')
                     .replace('>', '&gt;')
                     .replace('"', '&quot;')
                     .replace("'", '&apos;'))

        safe_title   = _xml_esc(str(title)[:64])
        safe_message = _xml_esc(str(message)[:256])

        try:
            ps = (
                'Add-Type -AssemblyName System.Windows.Forms; '
                '[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime]|Out-Null; '
                '[Windows.Data.Xml.Dom.XmlDocument,Windows.Data.Xml.Dom,ContentType=WindowsRuntime]|Out-Null; '
                f'$xml=\'<toast><visual><binding template="ToastGeneric"><text>{safe_title}</text><text>{safe_message}</text></binding></visual></toast>\'; '
                '$x=New-Object Windows.Data.Xml.Dom.XmlDocument; $x.LoadXml($xml); '
                '[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("PC Control").Show([Windows.UI.Notifications.ToastNotification]::new($x))'
            )
            subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                capture_output=True, timeout=10,
            )
        except Exception as e:
            print(f"Erro notificação: {e}")

    # ── Apps ──────────────────────────────────────────────────────────────────

    async def open_application(self, app_name):
        brave = r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
        apps = {
            'youtube':  lambda: subprocess.Popen([brave, "https://youtube.com"]),
            'brave':    lambda: subprocess.Popen([brave]),
            'ytmusic':  lambda: subprocess.Popen([brave, "https://music.youtube.com"]),
            'discord':  lambda: subprocess.Popen([os.path.expanduser(r"~\AppData\Local\Discord\Update.exe"), "--processStart", "Discord.exe"]),
            'steam':    lambda: subprocess.Popen([r"C:\Program Files (x86)\Steam\steam.exe"]),
            'league':   self._open_lol,
            'lol':      self._open_lol,
        }
        fn = apps.get((app_name or '').lower())
        if fn:
            try: fn()
            except Exception as e: print(f"Erro ao abrir {app_name}: {e}")
        else:
            print(f"App não configurado: {app_name}")

    def _open_lol(self):
        for path in [r"C:\Riot Games\Riot Client\RiotClientServices.exe",
                     r"C:\Program Files\Riot Games\Riot Client\RiotClientServices.exe"]:
            if os.path.exists(path):
                subprocess.Popen([path, "--launch-product=league_of_legends", "--launch-patchline=live"])
                return
        for path in [r"C:\Riot Games\League of Legends\LeagueClient.exe",
                     r"C:\Program Files\Riot Games\League of Legends\LeagueClient.exe"]:
            if os.path.exists(path):
                subprocess.Popen([path])
                return
        print("LoL não encontrado")

    # ── Conexão ───────────────────────────────────────────────────────────────

    async def connect(self):
        while True:
            try:
                print(f"\n[>] Conectando a {SERVER_URL} ...")
                async with websockets.connect(SERVER_URL) as ws:
                    await ws.send(json.dumps({
                        'type': 'register',
                        'macAddress': self.mac_address,
                        'ip': self._get_ip(),
                        'hostname': self.hostname,
                        'audioDevices': self.get_audio_devices(),
                        'systemInfo': self.get_system_info()
                    }))
                    print("[✓] Conectado ao servidor local!")
                    asyncio.create_task(self.send_heartbeat(ws))
                    async for message in ws:
                        data = json.loads(message)
                        if data['type'] == 'command':
                            await self.handle_command(data['command'], data.get('params', {}), ws)
            except websockets.exceptions.ConnectionClosed:
                print(f"[!] Conexão perdida. Tentando em {RECONNECT_DELAY}s...")
            except Exception as e:
                print(f"[!] Erro: {e}. Tentando em {RECONNECT_DELAY}s...")
            await asyncio.sleep(RECONNECT_DELAY)


def main():
    import io
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
    if hasattr(sys.stderr, 'buffer'):
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace', line_buffering=True)

    print("=" * 50)
    print("  PC CONTROL STAND-ALONE — Client")
    print("  Servidor: " + SERVER_URL)
    print("=" * 50)

    client = PCControlClient()
    try:
        asyncio.run(client.connect())
    except KeyboardInterrupt:
        print("\nCliente encerrado.")


if __name__ == "__main__":
    main()

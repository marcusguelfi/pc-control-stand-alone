# PC Control Stand-Alone

Controle total do seu PC Windows via browser, Alexa ou IFTTT — sem nenhuma dependência de cloud obrigatória.

---

## Visão Geral

O **PC Control Stand-Alone** é um sistema local composto por três partes que rodam juntas no mesmo computador:

| Componente | Arquivo | Descrição |
|---|---|---|
| **Tray App** | `tray_app.py` / `pc_control.exe` | Entry-point; fica na bandeja do Windows, sobe o servidor e o client, exibe menu rápido |
| **Servidor Node** | `server/index.js` | API REST + WebSocket na porta **3333**; serve a web UI e encaminha comandos |
| **Client Python** | `client/pc_client.py` / `pc_client.exe` | Recebe comandos via WebSocket e os executa no Windows (shutdown, TTS, áudio, etc.) |

```
  Browser / IFTTT / Alexa
          │  HTTP REST
    ┌─────▼──────┐
    │  Node :3333 │◄──── Web UI (localhost:3333)
    └─────┬──────┘
          │  WebSocket (localhost:3333)
    ┌─────▼──────┐
    │ PC Client   │──── executa comandos no Windows
    └────────────┘
```

---

## Pré-requisitos

| Dependência | Versão mínima | Observação |
|---|---|---|
| **Node.js** | 18+ | `node` e `npm` no PATH |
| **Python** | 3.10+ | `python` ou `python3` no PATH |
| **pip packages** | — | instalados automaticamente |

---

## Instalação

### Opção A — Instalador gráfico (recomendado)

1. Abra `build/` e execute `build.bat` para gerar os `.exe` em `dist/`
2. Execute `dist/instalador.exe`
3. Siga o assistente (escolha a pasta, instala deps, cria atalhos no Desktop e inicialização automática)

### Opção B — Manual

```bat
cd pc-control-stand-alone
install.bat
```

O script:
- Instala dependências Node (`npm install`)
- Instala dependências Python (`pip install -r requirements.txt`)
- Cria atalho de inicialização automática no Windows

### Opção C — Direto (sem instalar)

```bat
cd pc-control-stand-alone
run.bat
```

---

## Como Usar

Após iniciar, o ícone do **PC Control** aparece na bandeja do sistema (system tray).

- **Clique direito** no ícone para o menu:
  - Abrir Web UI
  - Reiniciar serviços
  - Ver log
  - Sair
- **Acesse** `http://localhost:3333` em qualquer browser da rede local

### Tabs da Web UI

| Tab | O que faz |
|---|---|
| **Controle** | Botões de ação rápida (desligar, suspender, mídia, apps…) + **Meus Botões** dinâmicos |
| **Configurar Botões** | Adiciona/edita/remove botões personalizados com qualquer comando |
| **Alexa / Matter** | Status do bridge Matter, QR code de comissionamento, lista de dispositivos virtuais |
| **Console** | Histórico dos últimos 50 comandos enviados ao client |
| **Configurações** | Voz TTS padrão, idioma, volume de fala, dispositivo de áudio padrão |

---

## Referência de Comandos

Todos os comandos são enviados via `POST /api/command` com body `{ "command": "...", "params": {} }`.

### Sistema

| Comando | Params | Descrição |
|---|---|---|
| `shutdown` | `delay` (minutos, opcional) | Desliga o PC |
| `cancel-shutdown` | — | Cancela desligamento agendado |
| `restart` | — | Reinicia o PC |
| `sleep` | — | Suspende o PC |
| `lock-pc` | — | Bloqueia a sessão |
| `monitor-off` | — | Desliga o monitor |

### Área de Trabalho

| Comando | Params | Descrição |
|---|---|---|
| `show-desktop` | — | Minimiza todas as janelas (Win+D) |
| `close-window` | — | Fecha janela ativa (Alt+F4) |
| `fullscreen` | — | Alterna tela cheia (F11) |

### Áudio

| Comando | Params | Descrição |
|---|---|---|
| `mute` | — | Liga/desliga mudo |
| `set-volume` | `level` (0–100) | Define volume direto |
| `volume-up` | `step` (padrão 5) | Aumenta volume |
| `volume-down` | `step` (padrão 5) | Diminui volume |
| `set-audio-device` | `deviceId` | Troca dispositivo de áudio padrão |

### Mídia

| Comando | Params | Descrição |
|---|---|---|
| `media-play-pause` | — | Play/Pause |
| `media-next` | — | Próxima faixa |
| `media-prev` | — | Faixa anterior |

### Teclado / Input

| Comando | Params | Descrição |
|---|---|---|
| `press-key` | `key` (str) ou `keys` (lista) | Pressiona tecla ou atalho |
| `type-text` | `text` | Digita texto na janela ativa |
| `clipboard-set` | `text` | Copia texto para a área de transferência |

### Apps & URLs

| Comando | Params | Descrição |
|---|---|---|
| `open-app` | `app` (nome ou caminho) | Abre aplicativo |
| `open-url` | `url` (http/https apenas) | Abre URL no browser padrão |

### Modos

| Comando | Params | Descrição |
|---|---|---|
| `cinema-mode` | — | Desliga monitor 2, mudo, play |
| `console-mode` | — | Configura para controle/gamepad |
| `retro-console` | — | Modo console retrô |
| `night-mode` | — | Modo noturno (brilho reduzido) |
| `dual-monitor` | — | Ativa segundo monitor |

### Notificações & TTS

| Comando | Params | Descrição |
|---|---|---|
| `notification` | `message`, `title` (opcional) | Exibe notificação Windows |
| `tts` | `text`, `voice` (opcional), `rate` (opcional) | Texto para fala |

### Exemplos de Params

```jsonc
// Desligar em 1 hora
{ "command": "shutdown", "params": { "delay": 60 } }

// Atalho de teclado
{ "command": "press-key", "params": { "keys": ["ctrl", "shift", "esc"] } }

// Abrir URL
{ "command": "open-url", "params": { "url": "https://youtube.com" } }

// TTS com voz específica
{ "command": "tts", "params": { "text": "Olá mundo", "voice": "Microsoft Maria Desktop", "rate": 150 } }

// Notificação personalizada
{ "command": "notification", "params": { "message": "Backup concluído", "title": "Sistema" } }
```

---

## API REST

Base URL: `http://localhost:3333`

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/api/status` | Status do client (conectado/desconectado), info do sistema |
| `POST` | `/api/command` | Envia comando ao client Python |
| `GET` | `/api/config` | Lê `config.json` (lista de dispositivos/botões) |
| `POST` | `/api/config` | Salva `config.json` |
| `GET` | `/api/settings` | Lê configurações (voz, idioma, volume…) |
| `POST` | `/api/settings` | Salva configurações |
| `GET` | `/api/matter/status` | Status do bridge Matter/Alexa |
| `POST` | `/api/matter/commission` | Inicia comissionamento Matter |
| `GET` | `/api/log` | Últimos 50 comandos executados |

---

## Botões Personalizados ("Meus Botões")

Na tab **Configurar Botões**, adicione quantos botões quiser. Cada botão tem:

- **Nome** — label exibido no botão
- **Comando** — qualquer comando da tabela acima
- **Params** — JSON com parâmetros (ex: `{"text": "Hora do café!"}`)

Depois de salvar, os botões aparecem automaticamente na seção **Meus Botões** na tab Controle.

---

## Estrutura de Arquivos

```
pc-control-stand-alone/
├── tray_app.py            # Entry-point: tray, watchdog, inicia server+client
├── config.json            # Botões/dispositivos configurados pelo usuário
├── pc_control.log         # Log de execução (gerado em runtime)
├── run.bat                # Inicia diretamente sem instalar
├── install.bat            # Instalação manual
├── uninstall.bat          # Desinstalação manual
├── start_hidden.vbs       # Wrapper VBS para inicialização silenciosa
├── server/
│   └── index.js           # Servidor Express + WebSocket
├── client/
│   └── pc_client.py       # Client Python: executa comandos no Windows
├── web/
│   └── index.html         # Web UI (SPA, sem framework)
├── matter-bridge/         # Bridge Matter/Alexa (Node.js)
├── build/
│   ├── build.bat          # Gera os 4 .exe com PyInstaller
│   ├── installer.py       # Assistente gráfico de instalação (tkinter)
│   └── uninstaller.py     # Desinstalador gráfico
└── dist/                  # (gerado pelo build) executáveis finais
    ├── pc_control.exe
    ├── pc_client.exe
    ├── instalador.exe
    └── desinstalar.exe
```

---

## Geração dos Executáveis

```bat
cd build
build.bat
```

Gera em `dist/`:

| Arquivo | Descrição |
|---|---|
| `pc_control.exe` | Tray app — executável principal |
| `pc_client.exe` | Client Python compilado (usado pelo tray em modo distribuído) |
| `instalador.exe` | Assistente de instalação gráfico |
| `desinstalar.exe` | Desinstalador gráfico |

> **Requisito**: Python e `pip` no PATH. O script instala `pyinstaller` automaticamente se necessário.

---

## Integração com IFTTT / Webhooks

Qualquer serviço que faça requisições HTTP pode enviar comandos:

```http
POST http://<IP-DO-PC>:3333/api/command
Content-Type: application/json

{
  "command": "tts",
  "params": { "text": "Você tem uma nova mensagem!" }
}
```

No IFTTT: use o applet **Webhooks** → URL acima com seu IP local (ou use ngrok/Cloudflare Tunnel para acesso externo).

---

## Integração com Alexa (Matter)

1. Acesse a tab **Alexa / Matter** na Web UI
2. Escaneie o QR code com o app Amazon Alexa ou use o código manual
3. Os dispositivos virtuais (ex: "Desligar PC", "Modo Cinema") aparecem no Alexa como dispositivos de casa inteligente
4. Use comandos de voz: _"Alexa, ligar Desligar PC"_

---

## Troubleshooting

| Problema | Solução |
|---|---|
| Client não conecta | Verifique `pc_control.log` na pasta raiz do projeto |
| Porta 3333 em uso | Defina `PORT=XXXX` como variável de ambiente antes de iniciar |
| TTS sem voz PT-BR | Instale "Microsoft Maria Desktop" nas configurações de idioma do Windows |
| `pystray` não instala | Execute `pip install pystray pillow` manualmente |
| Notificação não aparece | Verifique as permissões de notificação do Windows para Python/PowerShell |

---

## Dependências Python

```
websockets
pycaw
psutil
pyautogui
playsound
comtypes
pystray
pillow
```

Instale com:

```bat
pip install websockets pycaw psutil pyautogui playsound comtypes pystray pillow
```

## Dependências Node

```
express
cors
body-parser
ws
```

Instale com:

```bat
cd server
npm install
```

---

## Licença

MIT

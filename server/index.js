/**
 * PC Control Stand-Alone — Servidor Local
 * Roda junto com o client Python no mesmo PC.
 * Expõe a web UI e recebe comandos via REST/WebSocket.
 */

const express = require('express');
const cors = require('cors');
const bodyParser = require('body-parser');
const WebSocket = require('ws');
const fs = require('fs');
const path = require('path');

const app = express();
const PORT = process.env.PORT || 3333;
const WEB_DIR = path.join(__dirname, '..', 'web');
const CONFIG_PATH = path.join(__dirname, '..', 'config.json');
const MATTER_STATUS_PATH = path.join(__dirname, '..', 'matter-status.json');

// ─── Middleware ───────────────────────────────────────────────────────────────
app.use(cors());
app.use(bodyParser.json());
app.use(express.static(WEB_DIR));

// ─── Estado ───────────────────────────────────────────────────────────────────
let clientWS = null;          // WebSocket do client Python local
let systemInfo = {};
let audioDevices = [];
let commandLog = [];          // últimos 50 comandos

function logCommand(command, params, result) {
  commandLog.unshift({
    time: new Date().toLocaleTimeString('pt-BR'),
    command,
    params,
    result,
  });
  if (commandLog.length > 50) commandLog.pop();
}

// ─── Config (devices.json editável pelo usuário) ──────────────────────────────
function loadConfig() {
  try {
    if (fs.existsSync(CONFIG_PATH)) {
      return JSON.parse(fs.readFileSync(CONFIG_PATH, 'utf-8'));
    }
  } catch (e) { /* ignora */ }
  return { devices: getDefaultDevices() };
}

function saveConfig(cfg) {
  fs.writeFileSync(CONFIG_PATH, JSON.stringify(cfg, null, 2), 'utf-8');
}

function getDefaultDevices() {
  return [
    { "name": "Desligar PC",              "command": "shutdown" },
    { "name": "Suspender PC",            "command": "sleep" },
    { "name": "Reiniciar PC",            "command": "restart" },
    { "name": "Bloquear PC",             "command": "lock-pc" },
    { "name": "Apagar Tela",             "command": "monitor-off" },
    { "name": "Cancelar Desligamento",   "command": "cancel-shutdown" },
    { "name": "Desligar em 1 hora",      "command": "shutdown", "params": { "delay": 60 } },
    { "name": "Desligar em 2 horas",     "command": "shutdown", "params": { "delay": 120 } },
    { "name": "Modo Cinema",             "command": "cinema-mode" },
    { "name": "Modo Console",            "command": "console-mode" },
    { "name": "Modo Noturno",            "command": "night-mode" },
    { "name": "Ativar Segundo Monitor",  "command": "dual-monitor" },
    { "name": "Tela Cheia",              "command": "fullscreen" },
    { "name": "Mutar PC",                "command": "mute" },
    { "name": "Play/Pause",              "command": "media-play-pause" },
    { "name": "Alterar para Fone",       "command": "set-audio-device", "params": { "device": "G435" } },
    { "name": "Alterar para Caixa",      "command": "set-audio-device", "params": { "device": "Echo Pop" } },
    { "name": "Alterar para Monitor",    "command": "set-audio-device", "params": { "device": "NVIDIA" } },
    { "name": "Volume do PC",            "command": "set-volume", "type": "dimmer" },
    { "name": "Dizer sim ao Claude",     "command": "claude-yes" }
  ];
}

// Inicializar config se não existir
if (!fs.existsSync(CONFIG_PATH)) {
  saveConfig({ devices: getDefaultDevices() });
}

// ─── WebSocket ────────────────────────────────────────────────────────────────
const wss = new WebSocket.Server({ noServer: true });

wss.on('connection', (ws) => {
  console.log('[WS] Client Python conectado');
  clientWS = ws;

  ws.on('message', (message) => {
    try {
      const data = JSON.parse(message);

      if (data.type === 'register' || data.type === 'heartbeat') {
        if (data.systemInfo)  systemInfo   = data.systemInfo;
        if (data.audioDevices) audioDevices = data.audioDevices;
        if (data.type === 'register') {
          ws.send(JSON.stringify({ type: 'registered', success: true }));
          console.log(`[WS] Registrado: ${data.hostname}`);
        }
      } else if (data.type === 'command-feedback') {
        console.log(`[FB] ${data.command}: ${data.success ? 'OK' : 'ERRO'} — ${data.message || ''}`);
      }
    } catch (e) {
      console.error('[WS] Erro ao processar mensagem:', e.message);
    }
  });

  ws.on('close', () => {
    console.log('[WS] Client Python desconectado');
    clientWS = null;
  });
});

// ─── Enviar comando ao client Python ─────────────────────────────────────────
function sendCommand(command, params = {}) {
  if (!clientWS || clientWS.readyState !== WebSocket.OPEN) {
    return { success: false, error: 'Client Python não conectado' };
  }
  try {
    clientWS.send(JSON.stringify({ type: 'command', command, params, timestamp: Date.now() }));
    logCommand(command, params, 'enviado');
    return { success: true, message: 'Comando enviado' };
  } catch (e) {
    return { success: false, error: e.message };
  }
}

// ─── API REST ─────────────────────────────────────────────────────────────────

// Status geral
app.get('/api/status', (req, res) => {
  res.json({
    connected: !!(clientWS && clientWS.readyState === WebSocket.OPEN),
    systemInfo,
    audioDevices,
    port: PORT,
  });
});

// Enviar comando
app.post('/api/command', (req, res) => {
  const { command, params } = req.body;
  if (!command) return res.status(400).json({ success: false, error: 'command obrigatório' });
  res.json(sendCommand(command, params || {}));
});

// Enviar comando via URL (compatibilidade webhook/Alexa)
app.post('/api/command/:command', (req, res) => {
  const { command } = req.params;
  const params = req.body || {};
  res.json(sendCommand(command, params));
});

// Log de comandos
app.get('/api/log', (req, res) => {
  res.json(commandLog);
});

// ─── Config de dispositivos (botões editáveis) ────────────────────────────────
app.get('/api/config', (req, res) => {
  res.json(loadConfig());
});

app.post('/api/config', (req, res) => {
  try {
    const cfg = req.body;
    if (!cfg || !Array.isArray(cfg.devices)) {
      return res.status(400).json({ success: false, error: 'Formato inválido' });
    }
    saveConfig(cfg);
    res.json({ success: true });
  } catch (e) {
    res.status(500).json({ success: false, error: e.message });
  }
});

// Resetar config para padrão
app.post('/api/config/reset', (req, res) => {
  saveConfig({ devices: getDefaultDevices() });
  res.json({ success: true, devices: getDefaultDevices() });
});

// Áudio devices (lista do client)
app.get('/api/audio-devices', (req, res) => {
  res.json(audioDevices);
});

// Health
app.get('/api/health', (req, res) => {
  res.json({ status: 'ok', uptime: process.uptime() });
});

// ─── Matter Bridge ────────────────────────────────────────────────────────────

// Status do matter bridge (lido do arquivo escrito pelo processo bridge)
app.get('/api/matter/status', (req, res) => {
  try {
    if (fs.existsSync(MATTER_STATUS_PATH)) {
      const data = JSON.parse(fs.readFileSync(MATTER_STATUS_PATH, 'utf-8'));
      res.json(data);
    } else {
      res.json({ running: false, commissioned: false, qrCode: null, manualCode: null, devices: [] });
    }
  } catch (e) {
    res.json({ running: false, error: e.message });
  }
});

// Limpar commissioning (deletar pasta matter-data para re-parear)
app.post('/api/matter/reset', (req, res) => {
  try {
    const dataDir = path.join(__dirname, '..', 'matter-data');
    if (fs.existsSync(dataDir)) {
      fs.rmSync(dataDir, { recursive: true, force: true });
    }
    if (fs.existsSync(MATTER_STATUS_PATH)) {
      fs.unlinkSync(MATTER_STATUS_PATH);
    }
    res.json({ success: true, message: 'Commissioning resetado. Reinicie o Matter Bridge.' });
  } catch (e) {
    res.status(500).json({ success: false, error: e.message });
  }
});

// ─── Settings ─────────────────────────────────────────────────────────────────
app.get('/api/settings', (req, res) => {
  try {
    const cfg = loadConfig();
    res.json(cfg.settings || {});
  } catch (e) {
    res.status(500).json({ error: e.message });
  }
});

app.post('/api/settings', (req, res) => {
  try {
    const cfg = loadConfig();
    cfg.settings = Object.assign(cfg.settings || {}, req.body);
    saveConfig(cfg);
    res.json({ success: true });
  } catch (e) {
    res.status(500).json({ success: false, error: e.message });
  }
});

// SPA fallback
app.get('*', (req, res) => {
  res.sendFile(path.join(WEB_DIR, 'index.html'));
});

// ─── Iniciar servidor ─────────────────────────────────────────────────────────
const server = app.listen(PORT, '127.0.0.1', () => {
  console.log(`\n╔══════════════════════════════════════════╗`);
  console.log(`║  PC Control Stand-Alone                  ║`);
  console.log(`║  Web UI → http://localhost:${PORT}          ║`);
  console.log(`║  WebSocket pronto para o client Python   ║`);
  console.log(`╚══════════════════════════════════════════╝\n`);
});

server.on('upgrade', (req, socket, head) => {
  wss.handleUpgrade(req, socket, head, (ws) => wss.emit('connection', ws, req));
});

// Must be first: register Node.js platform
import "@matter/main/platform";

import { Environment, ServerNode, Endpoint, VendorId } from "@matter/main";
import { AggregatorEndpoint } from "@matter/main/endpoints/aggregator";
import { OnOffPlugInUnitDevice } from "@matter/main/devices/on-off-plug-in-unit";
import { DimmableLightDevice } from "@matter/main/devices/dimmable-light";
import { BridgedDeviceBasicInformationServer } from "@matter/main/behaviors/bridged-device-basic-information";
import { IdentifyServer } from "@matter/main/behaviors/identify";
import { readFileSync, writeFileSync, existsSync, mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const __dirname = dirname(fileURLToPath(import.meta.url));

// ── Configuração ──────────────────────────────────────────────────────────────
const SERVER_URL  = process.env.SERVER_URL  || "http://127.0.0.1:3333";
const DATA_DIR    = join(__dirname, "..", "matter-data");
const STATUS_FILE = join(__dirname, "..", "matter-status.json");
const CONFIG_FILE = join(__dirname, "..", "config.json");

// Criar diretório de dados se não existir
if (!existsSync(DATA_DIR)) mkdirSync(DATA_DIR, { recursive: true });

// Suprimir WARN de triggerEffect nos devices
class QuietIdentifyServer extends IdentifyServer {
    async triggerEffect() {}
}

// ── Helpers ───────────────────────────────────────────────────────────────────
function loadDevices() {
    try {
        if (existsSync(CONFIG_FILE)) {
            const cfg = JSON.parse(readFileSync(CONFIG_FILE, "utf8"));
            return cfg.devices || [];
        }
    } catch (e) { /* ignora */ }
    return [];
}

function saveStatus(data) {
    try {
        writeFileSync(STATUS_FILE, JSON.stringify({ ...data, updatedAt: Date.now() }, null, 2));
    } catch (e) { /* ignora */ }
}

async function callApi(command, params = {}) {
    try {
        const res = await fetch(`${SERVER_URL}/api/command/${command}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(params),
        });
        console.log(`[API] ${command}: HTTP ${res.status}`);
    } catch (err) {
        console.error(`[API] Erro ao chamar ${command}: ${err.message}`);
    }
}

// ── Main ──────────────────────────────────────────────────────────────────────
async function main() {
    const devices = loadDevices();
    console.log(`[Matter] ${devices.length} dispositivo(s) carregado(s) do config.json`);

    Environment.default.vars.set("path.root", DATA_DIR);

    const server = await ServerNode.create({
        id: "pc-matter-bridge-standalone",
        network: { port: 5540 },
        commissioning: {
            passcode: 20202021,
            discriminator: 3840,
        },
        productDescription: {
            name: "PC Bridge",
            deviceType: AggregatorEndpoint.deviceType,
        },
        basicInformation: {
            vendorName: "PC Control",
            vendorId: VendorId(0xfff1),
            nodeLabel: "PC Matter Bridge",
            productName: "PC Matter Bridge",
            productLabel: "PC Matter Bridge",
            productId: 0x8000,
            serialNumber: "pc-bridge-standalone-001",
            uniqueId: "pc-matter-bridge-standalone-001",
        },
    });

    const aggregator = new Endpoint(AggregatorEndpoint, { id: "aggregator" });
    await server.add(aggregator);

    const registeredDevices = [];

    for (const [index, device] of devices.entries()) {
        const id = `device-${index}`;

        if (device.type === "dimmer") {
            const ep = new Endpoint(
                DimmableLightDevice.with(BridgedDeviceBasicInformationServer, QuietIdentifyServer),
                {
                    id,
                    bridgedDeviceBasicInformation: { nodeLabel: device.name, reachable: true, uniqueId: `${id}-unique` },
                    onOff: { onOff: true },
                    levelControl: { currentLevel: 127, minLevel: 1, maxLevel: 254 },
                }
            );
            await aggregator.add(ep);
            ep.events.levelControl.currentLevel$Changed.on(async (level) => {
                const volume = Math.round(((level ?? 127) / 254) * 100);
                console.log(`[${device.name}] level ${level} → volume ${volume}%`);
                await callApi("set-volume", { volume });
            });
        } else {
            const ep = new Endpoint(
                OnOffPlugInUnitDevice.with(BridgedDeviceBasicInformationServer, QuietIdentifyServer),
                {
                    id,
                    bridgedDeviceBasicInformation: { nodeLabel: device.name, reachable: true, uniqueId: `${id}-unique` },
                    onOff: { onOff: false },
                }
            );
            await aggregator.add(ep);
            ep.events.onOff.onOff$Changed.on(async (value) => {
                console.log(`[${device.name}] ${value ? "ON → acionando" : "OFF"}`);
                if (value) {
                    await callApi(device.command, device.params ?? {});
                    // Auto-reset após 1.5s para permitir re-acionamento
                    setTimeout(async () => {
                        try {
                            await ep.set({ onOff: { onOff: false } });
                        } catch (err) {
                            console.error(`[${device.name}] Erro no reset: ${err.message}`);
                        }
                    }, 1500);
                }
            });
        }

        registeredDevices.push({ name: device.name, type: device.type ?? "switch", command: device.command });
        console.log(`[Bridge] Registrado: ${device.name} (${device.type ?? "switch"})`);
    }

    await server.start();

    const commissioned = server.lifecycle.isCommissioned;

    if (!commissioned) {
        const { qrPairingCode, manualPairingCode } = server.state.commissioning.pairingCodes;

        console.log("");
        console.log("╔═══════════════════════════════════════════════════╗");
        console.log("║      MATTER BRIDGE — PRONTO PARA PAREAR           ║");
        console.log("╚═══════════════════════════════════════════════════╝");
        console.log("");
        console.log("QR Code:", qrPairingCode);
        console.log("Código manual:", manualPairingCode);
        console.log("");
        console.log("No app Alexa: Dispositivos → '+' → Adicionar → Matter → Escanear QR");

        saveStatus({
            running: true,
            commissioned: false,
            qrCode: qrPairingCode,
            manualCode: manualPairingCode,
            deviceCount: registeredDevices.length,
            devices: registeredDevices,
        });
    } else {
        console.log("[Bridge] Já comissionado. Dispositivos disponíveis na Alexa.");
        saveStatus({
            running: true,
            commissioned: true,
            qrCode: null,
            manualCode: null,
            deviceCount: registeredDevices.length,
            devices: registeredDevices,
        });
    }
}

main().catch((err) => {
    console.error("[Bridge] Erro fatal:", err);
    saveStatus({ running: false, error: err.message });
    process.exit(1);
});

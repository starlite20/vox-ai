// vox.ai Electron main process.
//
// Two windows, deliberately never collapsed into one:
//   - overlayWindow: transparent, frameless, non-activating "glass pill" HUD.
//     CRITICAL CONSTRAINT: must NEVER take OS keyboard focus, or injected
//     keystrokes from the Python backend land in the overlay instead of the
//     user's actual target window. Enforced two ways (belt & suspenders):
//       1. `focusable: false` at construction time.
//       2. Always shown via `showInactive()`, never `.show()`.
//   - settingsWindow: ordinary, focusable "Enterprise Control Center". Shown by
//     default on manual launch; hidden on autostart (VOX_AUTOSTART env flag).

import { app, BrowserWindow, Tray, Menu, screen, globalShortcut } from "electron";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const isDev = !!process.env.VOX_DEV;
const DEV_SERVER = "http://localhost:5173";

const LOGO_DIR = path.join(__dirname, "..", "..", "logo");
const APP_ICON_ICO = path.join(LOGO_DIR, "icon.ico"); // Windows taskbar/window icon
const APP_ICON_PNG = path.join(LOGO_DIR, "icon.png"); // Tray (cross-platform)

let overlayWindow = null;
let settingsWindow = null;
let tray = null;

const OVERLAY_WIDTH = 320;
const OVERLAY_HEIGHT = 80;

function createOverlayWindow() {
  const { width, height } = screen.getPrimaryDisplay().workAreaSize;

  overlayWindow = new BrowserWindow({
    width: OVERLAY_WIDTH,
    height: OVERLAY_HEIGHT,
    x: Math.round((width - OVERLAY_WIDTH) / 2),
    y: height - OVERLAY_HEIGHT - 48,
    frame: false,
    transparent: true,
    alwaysOnTop: true,
    hasShadow: false,
    resizable: false,
    skipTaskbar: true,
    focusable: false, // belt-and-suspenders with showInactive() below
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
    },
  });

  overlayWindow.setAlwaysOnTop(true, "screen-saver");
  overlayWindow.setIgnoreMouseEvents(true, { forward: true });

  if (isDev) {
    overlayWindow.loadURL(`${DEV_SERVER}/overlay.html`);
  } else {
    overlayWindow.loadFile(path.join(__dirname, "..", "dist", "overlay.html"));
  }

  // NEVER call overlayWindow.show() — showInactive() is the whole point.
  overlayWindow.once("ready-to-show", () => {
    overlayWindow.showInactive();
  });

  if (isDev) {
    overlayWindow.webContents.on("did-fail-load", (_e, code, desc) => {
      console.error("[overlay] did-fail-load:", code, desc);
    });
    overlayWindow.webContents.on("console-message", (_e, _level, message) => {
      console.log("[overlay console]", message);
    });
  }
}

function createSettingsWindow({ show }) {
  settingsWindow = new BrowserWindow({
    width: 980,
    height: 720,
    show,
    frame: true,
    backgroundColor: "#0A0A0A",
    title: "vox.ai — Enterprise Control Center",
    icon: APP_ICON_ICO,
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
    },
  });

  if (isDev) {
    settingsWindow.loadURL(`${DEV_SERVER}/settings.html`);
  } else {
    settingsWindow.loadFile(path.join(__dirname, "..", "dist", "settings.html"));
  }

  if (isDev) {
    settingsWindow.webContents.on("did-fail-load", (_e, code, desc) => {
      console.error("[settings] did-fail-load:", code, desc);
    });
    settingsWindow.webContents.on("console-message", (_e, _level, message) => {
      if (message.includes("Error") || message.includes("error")) {
        console.log("[settings console]", message);
      }
    });
  }

  settingsWindow.on("close", (e) => {
    // Hide instead of destroy so tray -> Settings can reopen it instantly.
    if (!app.isQuiting) {
      e.preventDefault();
      settingsWindow.hide();
    }
  });
}

function createTray() {
  tray = new Tray(APP_ICON_PNG);
  tray.setToolTip("vox.ai");
  tray.setContextMenu(
    Menu.buildFromTemplate([
      {
        label: "Settings",
        click: () => {
          settingsWindow.show();
          settingsWindow.focus();
        },
      },
      { label: "Toggle Engaged (manual override)", click: () => toggleEngaged() },
      { type: "separator" },
      {
        label: "Quit",
        click: () => {
          app.isQuiting = true;
          app.quit();
        },
      },
    ])
  );
}

function toggleEngaged() {
  overlayWindow?.webContents.send("manual-toggle");
}

app.whenReady().then(() => {
  const manualLaunch = !process.env.VOX_AUTOSTART;

  createOverlayWindow();
  createSettingsWindow({ show: manualLaunch });
  createTray();

  // Fallback manual override (Priority 4 safety net): global hotkey toggles
  // ENGAGED/DORMANT independent of the wake word.
  globalShortcut.register("CommandOrControl+Shift+V", toggleEngaged);

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) createOverlayWindow();
  });
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});

app.on("will-quit", () => {
  globalShortcut.unregisterAll();
});

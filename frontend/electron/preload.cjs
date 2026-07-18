// .cjs extension forces CommonJS regardless of package.json's "type": "module" —
// Electron preload scripts must be CommonJS (ESM preload requires sandbox:false +
// newer Electron config we're not using here).
const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("voxBridge", {
  onManualToggle: (callback) => {
    const listener = () => callback();
    ipcRenderer.on("manual-toggle", listener);
    return () => ipcRenderer.removeListener("manual-toggle", listener);
  },
});

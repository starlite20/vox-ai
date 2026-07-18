"""vox.ai Enterprise Bootstrapper (vox_deploy.exe)

A genuinely functional installer: it really does set up the backend venv, build
the Rust STT bridge, fetch the model checkpoints, install/pull Ollama + gemma:2b,
and build the Electron frontend, then launches the whole app. It is packaged with
PyInstaller into a single vox_deploy.exe (see build.bat in this directory).

CPU-only by design: this project doesn't use PyTorch/NeMo at all (STT runs via the
Rust transcribe-rs bridge, ONNX Runtime CPU execution provider only), so there is
no CUDA/GPU toolkit step here, ever — matching the project's hard CPU-only
constraint. Nothing to strip; there was never anything to install.

Each step runs for real and reports real success/failure — if a prerequisite is
missing (e.g. no Rust toolchain to build the STT bridge from source), the step
fails visibly with an actionable message rather than silently faking success.
"""
from __future__ import annotations

import queue
import shutil
import subprocess
import sys
import tarfile
import threading
import tkinter as tk
import urllib.request
import zipfile
from pathlib import Path
from tkinter import ttk

if getattr(sys, "frozen", False):
    # PyInstaller onefile: __file__ resolves to a temp extraction path (_MEIxxxxxx),
    # NOT this script's real location, so REPO_ROOT would be nonsense if derived
    # from __file__ here. Use the .exe's own on-disk location instead — it's built
    # to live in bootstrapper/, so repo root is two levels up from there too.
    REPO_ROOT = Path(sys.executable).resolve().parent.parent
else:
    REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
STT_BRIDGE_DIR = REPO_ROOT / "stt-bridge"
FRONTEND_DIR = REPO_ROOT / "frontend"
LOGO_ICON_PNG = REPO_ROOT / "logo" / "icon.png"

VENV_PY = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"
STT_BRIDGE_EXE = STT_BRIDGE_DIR / "target" / "release" / "stt-bridge.exe"
# v2 (English-only), not v3 (multilingual): switched after live testing showed v2
# is measurably more accurate for our English-only command grammar. Keep this in
# sync with backend/config.py's STT_MODEL_DIR — they must point at the same model.
PARAKEET_MODEL_DIR = STT_BRIDGE_DIR / "models" / "parakeet-tdt-0.6b-v2-int8"
PARAKEET_TARBALL_URL = "https://blob.handy.computer/parakeet-v2-int8.tar.gz"
VOSK_MODEL_DIR = BACKEND_DIR / "models" / "vosk-model-small-en-us-0.15"
VOSK_ZIP_URL = "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"

DARK_BG = "#0A0A0A"
PANEL_BG = "#121212"
GREEN = "#00FF00"
CYAN = "#00FFFF"
FG = "#DDDDDD"


class Step:
    def __init__(self, name: str, fn):
        self.name = name
        self.fn = fn


def run_cmd(args, cwd=None, log=None) -> bool:
    """Run a command, streaming output to `log`. Returns True on exit code 0.

    shell=True is required on Windows for commands like npm/ollama that resolve
    to .cmd/.bat shims rather than a real .exe — subprocess.Popen can't launch
    those directly without going through a shell. All callers here pass fixed,
    hardcoded argument lists (no interpolated user input), so this is safe.
    """
    try:
        proc = subprocess.Popen(
            args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, bufsize=1, encoding="utf-8", errors="replace",
            shell=True,
        )
        for line in proc.stdout:
            if log:
                log(line.rstrip())
        return proc.wait() == 0
    except FileNotFoundError as e:
        if log:
            log(f"  ERROR: {e}")
        return False


def step_backend_venv(log) -> bool:
    if not VENV_PY.exists():
        log("Creating Python 3.12 backend venv...")
        # Deliberately py -3.12, not the system default: this repo needs 3.12
        # specifically (pyaudio/vosk wheels lag newer Python releases).
        if not run_cmd(["py", "-3.12", "-m", "venv", str(BACKEND_DIR / ".venv")], log=log):
            log("  Could not create a Python 3.12 venv. Install Python 3.12 "
                "(py -3.12 must resolve) and re-run.")
            return False
    log("Installing backend Python dependencies...")
    return run_cmd(
        [str(VENV_PY), "-m", "pip", "install", "-q", "-r", "requirements.txt"],
        cwd=BACKEND_DIR, log=log,
    )


def step_stt_bridge(log) -> bool:
    if STT_BRIDGE_EXE.exists():
        log("stt-bridge.exe already built.")
        return True
    cargo = shutil.which("cargo")
    if not cargo:
        log("  Rust toolchain not found (cargo missing). Install via "
            "https://rustup.rs and re-run to build the STT bridge.")
        return False
    log("Building stt-bridge (Rust, CPU-only ONNX Runtime)...")
    return run_cmd(["cargo", "build", "--release"], cwd=STT_BRIDGE_DIR, log=log)


def _download(url: str, dest: Path, log) -> bool:
    log(f"Downloading {url} ...")
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(url, dest)
        return True
    except Exception as e:
        log(f"  Download failed: {e}")
        return False


def step_parakeet_model(log) -> bool:
    if PARAKEET_MODEL_DIR.exists():
        log("Parakeet STT model already present.")
        return True
    tarball = STT_BRIDGE_DIR / "models" / "parakeet-v2-int8.tar.gz"
    if not _download(PARAKEET_TARBALL_URL, tarball, log):
        return False
    log("Extracting Parakeet model (~600MB, this takes a moment)...")
    with tarfile.open(tarball, "r:gz") as tf:
        tf.extractall(tarball.parent)
    tarball.unlink(missing_ok=True)
    return PARAKEET_MODEL_DIR.exists()


def step_vosk_model(log) -> bool:
    if VOSK_MODEL_DIR.exists():
        log("Vosk wake-word model already present.")
        return True
    zip_path = BACKEND_DIR / "models" / "vosk-model-small-en-us-0.15.zip"
    if not _download(VOSK_ZIP_URL, zip_path, log):
        return False
    log("Extracting Vosk model...")
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(zip_path.parent)
    zip_path.unlink(missing_ok=True)
    return VOSK_MODEL_DIR.exists()


def step_ollama(log) -> bool:
    if shutil.which("ollama"):
        log("Ollama already installed.")
    else:
        log("Ollama not found. Installing via winget (CPU-only, no CUDA)...")
        if not run_cmd(
            ["winget", "install", "--id", "Ollama.Ollama", "-e", "--silent",
             "--accept-source-agreements", "--accept-package-agreements"],
            log=log,
        ):
            log("  Could not install Ollama automatically. Install manually "
                "from https://ollama.com and re-run.")
            return False
    log("Pulling gemma:2b (primary, local, CPU-only LLM)...")
    return run_cmd(["ollama", "pull", "gemma:2b"], log=log)


def step_frontend(log) -> bool:
    if not shutil.which("npm"):
        log("  Node.js/npm not found. Install Node.js and re-run.")
        return False
    if not (FRONTEND_DIR / "node_modules").exists():
        log("Installing frontend dependencies (Electron, React, Tailwind)...")
        if not run_cmd(["npm", "install"], cwd=FRONTEND_DIR, log=log):
            return False
    log("Building frontend (overlay + settings windows)...")
    return run_cmd(["npm", "run", "build"], cwd=FRONTEND_DIR, log=log)


STEPS = [
    Step("Backend Python environment", step_backend_venv),
    Step("STT bridge (Rust, CPU-only)", step_stt_bridge),
    Step("Parakeet speech model", step_parakeet_model),
    Step("Vosk wake-word model", step_vosk_model),
    Step("Ollama + gemma:2b", step_ollama),
    Step("Frontend (Electron/React/Tailwind)", step_frontend),
]


class BootstrapperUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.q: queue.Queue = queue.Queue()
        self.all_ok = True

        root.title("vox.ai — Enterprise Bootstrapper")
        root.configure(bg=DARK_BG)
        root.geometry("720x520")
        try:
            # Tk 8.6+ PhotoImage reads PNG natively; no .ico conversion needed
            # for the in-app window icon (that's only required for the .exe's
            # own file icon, handled separately via PyInstaller's --icon flag).
            icon_img = tk.PhotoImage(file=str(LOGO_ICON_PNG))
            root.iconphoto(True, icon_img)
            self._icon_img = icon_img  # keep a reference; Tk drops GC'd images
        except Exception:
            pass  # cosmetic only — never block the bootstrapper on a missing icon

        tk.Label(
            root, text="Initializing Post-Physical Paradigm...",
            bg=DARK_BG, fg=GREEN, font=("Consolas", 16, "bold"),
        ).pack(pady=(20, 4))
        tk.Label(
            root, text="vox.ai — CPU-only, no CUDA, no smoke and mirrors.",
            bg=DARK_BG, fg="#666666", font=("Consolas", 9),
        ).pack(pady=(0, 12))

        style = ttk.Style()
        style.theme_use("default")
        style.configure("Vox.Horizontal.TProgressbar", troughcolor=PANEL_BG,
                         background=CYAN, thickness=8)
        self.progress = ttk.Progressbar(
            root, style="Vox.Horizontal.TProgressbar", length=660,
            maximum=len(STEPS), mode="determinate",
        )
        self.progress.pack(pady=(0, 12))

        self.log_text = tk.Text(
            root, bg="black", fg=GREEN, font=("Consolas", 9),
            insertbackground=GREEN, relief="flat", height=20,
        )
        self.log_text.pack(fill="both", expand=True, padx=20)
        self.log_text.configure(state="disabled")

        self.launch_btn = tk.Button(
            root, text="Launch vox.ai", state="disabled", bg=PANEL_BG, fg=GREEN,
            font=("Consolas", 11, "bold"), relief="flat", padx=20, pady=8,
            command=self.launch,
        )
        self.launch_btn.pack(pady=16)

        threading.Thread(target=self._run_steps, daemon=True).start()
        root.after(100, self._drain_queue)

    def _log(self, line: str) -> None:
        self.q.put(("log", line))

    def _run_steps(self) -> None:
        for i, step in enumerate(STEPS):
            self._log(f"\n=== [{i+1}/{len(STEPS)}] {step.name} ===")
            ok = step.fn(self._log)
            self.q.put(("progress", i + 1))
            if not ok:
                self.all_ok = False
                self._log(f"  [FAILED] {step.name}")
        self.q.put(("done", self.all_ok))

    def _drain_queue(self) -> None:
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == "log":
                    self.log_text.configure(state="normal")
                    self.log_text.insert("end", payload + "\n")
                    self.log_text.see("end")
                    self.log_text.configure(state="disabled")
                elif kind == "progress":
                    self.progress["value"] = payload
                elif kind == "done":
                    self.launch_btn.configure(
                        state="normal",
                        text="Launch vox.ai" if payload else "Launch vox.ai (partial setup)",
                    )
        except queue.Empty:
            pass
        self.root.after(100, self._drain_queue)

    def launch(self) -> None:
        self._log("\nLaunching backend + Electron UI...")
        if VENV_PY.exists():
            subprocess.Popen([str(VENV_PY), "main.py"], cwd=BACKEND_DIR)
        subprocess.Popen(["npm", "start"], cwd=FRONTEND_DIR, shell=True)
        self._log("Launched. This window can be closed.")


def main() -> None:
    root = tk.Tk()
    BootstrapperUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()

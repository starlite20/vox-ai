"""STT bridge — talks to the Rust `stt-bridge` CLI (Parakeet int8 ONNX, CPU).

The Rust binary is run once in `--serve` mode so the ~1.3s model load is paid a
single time. We then hand it one WAV file path per line on stdin and read one
`{"text": "..."}` JSON line per utterance from stdout.

This deliberately keeps STT out of Python (no torch/NeMo), which also dodges the
Python-3.14 wheel problem — the backend venv is 3.12 but STT is a separate process.
"""
from __future__ import annotations

import json
import subprocess
import threading
from pathlib import Path

from config import STT_BRIDGE_EXE, STT_MODEL_DIR


class SttBridge:
    def __init__(self, exe: Path = STT_BRIDGE_EXE, model_dir: Path = STT_MODEL_DIR):
        self.exe = Path(exe)
        self.model_dir = Path(model_dir)
        self._proc: subprocess.Popen | None = None
        self._lock = threading.Lock()
        self._ready = threading.Event()

    def start(self) -> None:
        if not self.exe.exists():
            raise FileNotFoundError(
                f"stt-bridge binary not found at {self.exe}. Build it: "
                f"run stt-bridge/build.bat"
            )
        if not self.model_dir.exists():
            raise FileNotFoundError(f"STT model dir not found at {self.model_dir}")

        self._proc = subprocess.Popen(
            [str(self.exe), str(self.model_dir), "--serve"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,  # line-buffered
        )
        # Drain stderr in the background: it carries the "ready" signal and timings.
        threading.Thread(target=self._pump_stderr, daemon=True).start()
        if not self._ready.wait(timeout=60):
            raise TimeoutError("stt-bridge did not report ready within 60s")

    def _pump_stderr(self) -> None:
        assert self._proc and self._proc.stderr
        for line in self._proc.stderr:
            line = line.rstrip()
            if "ready" in line:
                self._ready.set()
            # Uncomment for verbose STT timing:
            # print(f"[stt] {line}")

    def transcribe(self, wav_path: str | Path) -> str:
        """Send one WAV path, return the transcribed text (may be empty on error)."""
        if not self._proc or self._proc.poll() is not None:
            raise RuntimeError("stt-bridge process is not running")
        with self._lock:
            assert self._proc.stdin and self._proc.stdout
            self._proc.stdin.write(f"{wav_path}\n")
            self._proc.stdin.flush()
            out = self._proc.stdout.readline()
        if not out:
            return ""
        try:
            return json.loads(out).get("text", "").strip()
        except json.JSONDecodeError:
            return ""

    def stop(self) -> None:
        if self._proc and self._proc.poll() is None:
            try:
                if self._proc.stdin:
                    self._proc.stdin.close()
                self._proc.terminate()
                self._proc.wait(timeout=5)
            except Exception:
                self._proc.kill()

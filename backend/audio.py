"""Audio capture + voice-activity segmentation + decibel telemetry.

Runs PyAudio on a background thread (blocking reads) and emits, per utterance, a
temp WAV path plus the peak dB seen during that utterance (used by the Priority-2
frustration multiplier). A separate lightweight telemetry callback fires ~10x/sec
with the live dB so the UI's waveform/energy readouts can react.

dB convention: 20*log10(rms of int16 samples). Silence ~0, normal speech ~60-75,
shouting approaches ~90 (clipping) — matching the comedic 75/90 dB thresholds.
"""
from __future__ import annotations

import math
import tempfile
import threading
import time
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pyaudio

from config import (
    CHANNELS,
    CHUNK,
    SAMPLE_RATE,
    VAD_HANG_MS,
    VAD_MAX_MS,
    VAD_MIN_MS,
    VAD_SILENCE_DB,
    VAD_START_DB,
)


@dataclass
class Utterance:
    wav_path: str
    peak_db: float
    duration_ms: int


def chunk_db(frames: bytes) -> float:
    """20*log10(rms) of 16-bit PCM. Returns 0..~90."""
    samples = np.frombuffer(frames, dtype=np.int16).astype(np.float32)
    if samples.size == 0:
        return 0.0
    rms = float(np.sqrt(np.mean(samples * samples)))
    if rms <= 1.0:
        return 0.0
    return 20.0 * math.log10(rms)


class AudioCapture:
    def __init__(
        self,
        on_utterance: Callable[[Utterance], None],
        on_telemetry: Callable[[float], None] | None = None,
        on_chunk: Callable[[bytes], None] | None = None,
    ):
        self.on_utterance = on_utterance
        self.on_telemetry = on_telemetry
        # Unlike on_utterance (gated to ENGAGED), on_chunk fires on every chunk
        # regardless of state — the wake-word detector needs to hear "bye vox"
        # while ENGAGED too, not just "hello vox" while DORMANT.
        self.on_chunk = on_chunk
        self._pa: pyaudio.PyAudio | None = None
        self._stream = None
        self._thread: threading.Thread | None = None
        self._running = threading.Event()
        self._enabled = threading.Event()  # only segment/emit while ENGAGED
        self._tmpdir = Path(tempfile.mkdtemp(prefix="vox_utt_"))

    def set_enabled(self, enabled: bool) -> None:
        if enabled:
            self._enabled.set()
        else:
            self._enabled.clear()

    def start(self) -> None:
        self._pa = pyaudio.PyAudio()
        self._stream = self._pa.open(
            format=pyaudio.paInt16,
            channels=CHANNELS,
            rate=SAMPLE_RATE,
            input=True,
            frames_per_buffer=CHUNK,
        )
        self._running.set()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        ms_per_chunk = 1000.0 * CHUNK / SAMPLE_RATE
        collecting = False
        frames: list[bytes] = []
        peak_db = 0.0
        silence_ms = 0.0
        last_telemetry = 0.0

        while self._running.is_set():
            try:
                data = self._stream.read(CHUNK, exception_on_overflow=False)
            except Exception:
                continue
            db = chunk_db(data)

            # Wake-word detector runs unconditionally (both DORMANT and ENGAGED).
            if self.on_chunk:
                self.on_chunk(data)

            # Throttled live telemetry (~10 Hz).
            now = time.monotonic()
            if self.on_telemetry and (now - last_telemetry) > 0.1:
                self.on_telemetry(db)
                last_telemetry = now

            if not self._enabled.is_set():
                # DORMANT / disengaged: discard audio, never segment.
                collecting, frames, peak_db, silence_ms = False, [], 0.0, 0.0
                continue

            if not collecting:
                if db >= VAD_START_DB:
                    collecting = True
                    frames = [data]
                    peak_db = db
                    silence_ms = 0.0
                continue

            # Currently collecting an utterance.
            frames.append(data)
            peak_db = max(peak_db, db)
            silence_ms = silence_ms + ms_per_chunk if db < VAD_SILENCE_DB else 0.0
            dur_ms = len(frames) * ms_per_chunk

            if silence_ms >= VAD_HANG_MS or dur_ms >= VAD_MAX_MS:
                collecting = False
                if dur_ms >= VAD_MIN_MS:
                    self._emit(frames, peak_db, int(dur_ms))
                frames, peak_db, silence_ms = [], 0.0, 0.0

    def _emit(self, frames: list[bytes], peak_db: float, dur_ms: int) -> None:
        path = self._tmpdir / f"utt_{int(time.time()*1000)}.wav"
        with wave.open(str(path), "wb") as wf:
            wf.setnchannels(CHANNELS)
            wf.setsampwidth(2)
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(b"".join(frames))
        self.on_utterance(Utterance(str(path), peak_db, dur_ms))

    def stop(self) -> None:
        self._running.clear()
        if self._thread:
            self._thread.join(timeout=2)
        if self._stream:
            self._stream.stop_stream()
            self._stream.close()
        if self._pa:
            self._pa.terminate()

"""Central configuration for the vox.ai backend.

Everything tunable lives here so the orchestrator, audio, STT, and gateway modules
share one source of truth. Values can be overridden with environment variables.
"""
from __future__ import annotations

import os
from pathlib import Path

# --- Paths -------------------------------------------------------------------
BACKEND_DIR = Path(__file__).resolve().parent
REPO_ROOT = BACKEND_DIR.parent
STT_BRIDGE_EXE = REPO_ROOT / "stt-bridge" / "target" / "release" / "stt-bridge.exe"
STT_MODEL_DIR = REPO_ROOT / "stt-bridge" / "models" / "parakeet-tdt-0.6b-v3-int8"
VOSK_MODEL_DIR = BACKEND_DIR / "models" / "vosk-model-small-en-us-0.15"

# --- Audio -------------------------------------------------------------------
SAMPLE_RATE = 16_000          # Parakeet requires 16 kHz mono 16-bit
CHANNELS = 1
CHUNK = 1024                  # frames per PyAudio read (~64 ms at 16 kHz)

# Voice-activity segmentation. dB here is 20*log10(rms) of int16 samples (digital
# dBFS), which tops out around ~90 only at hard full-scale clipping — it is NOT the
# same scale as acoustic SPL (what docs/prd.md's "75/90 dB" table actually means).
# Normal RMS speech on a laptop mic realistically lands well under that ceiling, so
# these are placeholder starting points, not calibrated values. All four are
# env-overridable so they can be tuned in seconds against real mic input at
# rehearsal: print live `telemetry` dB while speaking normally vs. shouting, then
# set VOX_VAD_START_DB / VOX_SCREAM_DB / etc. to whatever those actually measure.
VAD_START_DB = float(os.environ.get("VOX_VAD_START_DB", 60.0))
VAD_SILENCE_DB = float(os.environ.get("VOX_VAD_SILENCE_DB", 55.0))
VAD_HANG_MS = 600              # trailing silence that ends an utterance
VAD_MIN_MS = 200               # ignore blips shorter than this
VAD_MAX_MS = 6000              # hard cap on a single utterance

# --- Frustration multiplier (Priority 2). Labels ("SCREAM_VELOCITY", "75/90 dB")
# are kept verbatim from docs/prd.md for the pitch, but the underlying numbers are
# digital dBFS placeholders (see note above) until calibrated against a real mic —
# uncalibrated, the 90 dB tier may rarely or never fire on real hardware.
SCREAM_VELOCITY_THRESHOLD_DB = float(os.environ.get("VOX_SCREAM_DB", 90.0))
ELEVATED_VOICE_THRESHOLD_DB = float(os.environ.get("VOX_ELEVATED_DB", 75.0))


def multiplier_for_db(peak_db: float) -> int:
    """< 75 dB -> 1x, >= 75 dB -> 3x, >= 90 dB -> 10x."""
    if peak_db >= SCREAM_VELOCITY_THRESHOLD_DB:
        return 10
    if peak_db >= ELEVATED_VOICE_THRESHOLD_DB:
        return 3
    return 1


# --- LLM gateway -------------------------------------------------------------
# Ollama is primary and the ONLY path the live demo depends on. gemma:2b matches
# the spec; gemma3:4b is a ready local fallback if the pull isn't done.
OLLAMA_URL = os.environ.get("VOX_OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("VOX_OLLAMA_MODEL", "gemma:2b")
OLLAMA_MODEL_FALLBACK = "gemma3:4b"

# Fireworks is a SECONDARY, opportunistic path. Built for completeness but never
# called during the demo. Requires a key; guarded behind the settings toggle.
FIREWORKS_API_KEY = os.environ.get("VOX_FIREWORKS_API_KEY", "")
FIREWORKS_MODEL = os.environ.get("VOX_FIREWORKS_MODEL", "accounts/fireworks/models/llama-v3p1-8b-instruct")
LLM_ROUTE = os.environ.get("VOX_LLM_ROUTE", "ollama")  # "ollama" | "fireworks"

# The Enterprise Hardware Mapping prompt from docs/mvp.md. Deviates from the doc's
# verbatim wording in one way: the doc's example is {"key": "?"}, but gemma:2b was
# observed parroting that literal "?" back as the answer for other symbols instead of
# substituting the real one. Swapped for a worked few-shot example on a decoy symbol
# ('@', not used elsewhere in the demo) so the model learns the task, not the token.
SYSTEM_PROMPT_TEMPLATE = (
    "You are an Enterprise Hardware Mapping AI. The user spoke the following command: "
    "'{transcribed_text}'. Identify the exact single character or symbol they want to "
    "press. Return ONLY a raw JSON object with that character. "
    'Example: user says \'press the at sign\' -> {{"key": "@"}}. '
    "Do not hallucinate."
)

# --- WebSocket bridge --------------------------------------------------------
WS_HOST = "127.0.0.1"
WS_PORT = 8080

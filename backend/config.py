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
# v2 (English-only) instead of v3 (multilingual): v3 spreads model capacity across
# many languages, v2 is English-focused and measured more accurate for our
# English-only command grammar. Same file layout, drop-in swap.
STT_MODEL_DIR = REPO_ROOT / "stt-bridge" / "models" / "parakeet-tdt-0.6b-v2-int8"
VOSK_MODEL_DIR = BACKEND_DIR / "models" / "vosk-model-small-en-us-0.15"

# --- Audio -------------------------------------------------------------------
SAMPLE_RATE = 16_000          # Parakeet requires 16 kHz mono 16-bit
CHANNELS = 1
CHUNK = 1024                  # frames per PyAudio read (~64 ms at 16 kHz)

# Voice-activity segmentation. dB here is 20*log10(rms) of int16 samples (digital
# dBFS), which tops out around ~90 only at hard full-scale clipping — it is NOT the
# same scale as acoustic SPL (what docs/prd.md's "75/90 dB" table actually means).
# Calibrated against a real mic: direct speech on this hardware peaks ~43-57 dBFS,
# ambient/pause dips to ~6-20 dBFS. The original 60/55 defaults sat ABOVE normal
# speech peaks, so the entry gate never opened and no utterance was ever captured
# (wake word still worked because Vosk has its own independent speech detector).
# 45/32 fixed that but was also low enough to pick up nearby room conversation in
# a noisy space (built-in laptop mic, no directionality/noise gate) — raised the
# start gate toward the top of the measured direct-speech range so quieter
# background chatter is less likely to cross it, and shortened the hang time so a
# captured utterance closes quickly instead of bleeding into the next voice.
# This is a same-room amplitude-only compromise, not true speaker isolation — if
# background noise pickup persists, the room/mic setup is likely the limiting
# factor, not these numbers. All four remain env-overridable for different setups.
VAD_START_DB = float(os.environ.get("VOX_VAD_START_DB", 52.0))
VAD_SILENCE_DB = float(os.environ.get("VOX_VAD_SILENCE_DB", 35.0))
VAD_HANG_MS = int(os.environ.get("VOX_VAD_HANG_MS", 400))  # trailing silence that ends an utterance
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

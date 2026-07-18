"""Wake-word keyword spotting via Vosk (small offline model, no account/training).

Runs continuously in BOTH DORMANT and ENGAGED states (unlike the Parakeet VAD
segmenter, which is gated to ENGAGED only) — "bye vox" has to be caught while
engaged, so this can't just be a dormant-only gate.

Grammar-constrained recognition (KaldiRecognizer with a fixed phrase list) keeps
this cheap and reliable: normal commands like "press the letter b" fall through to
"[unk]" and never collide with the wake phrases, so this can safely run alongside
the Parakeet pipeline without fighting it.
"""
from __future__ import annotations

import json

from vosk import KaldiRecognizer, Model, SetLogLevel

from config import SAMPLE_RATE, VOSK_MODEL_DIR

# Suppress Vosk's verbose Kaldi logging (LOG lines to stderr) in normal operation.
SetLogLevel(-1)

GRAMMAR = json.dumps(["hello vox", "bye vox", "[unk]"])


class WakeWordDetector:
    def __init__(self):
        self._model = Model(str(VOSK_MODEL_DIR))
        self._rec = KaldiRecognizer(self._model, SAMPLE_RATE, GRAMMAR)

    def feed(self, chunk: bytes) -> str | None:
        """Feed one audio chunk. Returns 'hello vox' / 'bye vox' on a completed
        detection, else None. Resets recognizer state after EVERY completed
        utterance (matched or not) — without this, the grammar-constrained
        recognizer's internal decoder state does not reliably reset itself and
        silently stops detecting the next phrase (observed: 'hello vox' fires,
        a subsequent 'bye vox' on a fresh audio stream then never does)."""
        if self._rec.AcceptWaveform(chunk):
            result = json.loads(self._rec.Result())
            text = result.get("text", "")
            self._rec.Reset()
            if text in ("hello vox", "bye vox"):
                return text
        return None

"""vox.ai backend orchestrator.

Wires the whole Priority-1/2 loop together:

    mic -> AudioCapture (segment + dB) -> STT (Parakeet) -> resolver
        -> [symbol? -> semantic gateway] -> PyAutoGUI injection (x multiplier)
        -> WebSocket event frames -> Electron UI

Holds the DORMANT / ENGAGED / PROCESSING state machine. In DORMANT the audio is
discarded and Parakeet is never invoked; engagement is driven by the wake word
(Priority 4) or a manual toggle. For core-loop testing before the wake word exists,
launch with --start-engaged.
"""
from __future__ import annotations

import argparse
import asyncio
import random
import time

import config
from audio import AudioCapture, Utterance
from gateway import get_gateway
from injector import inject
from resolver import resolve
from stt import SttBridge
from wakeword import WakeWordDetector
from ws_server import WsServer

DORMANT, ENGAGED, PROCESSING = "DORMANT", "ENGAGED", "PROCESSING"


def _ts() -> str:
    return time.strftime("%H:%M:%S")


class Orchestrator:
    def __init__(self, start_engaged: bool = False):
        self.state = DORMANT
        self.start_engaged = start_engaged
        self.latest_db = 0.0
        self.current_multiplier = 1

        self.loop: asyncio.AbstractEventLoop | None = None
        self.utt_queue: asyncio.Queue[Utterance] = asyncio.Queue()

        self.stt = SttBridge()
        self.gateway = get_gateway()
        self.wakeword = WakeWordDetector()
        self.ws = WsServer(on_command=self._on_command, on_connect=self._on_connect)
        self.audio = AudioCapture(
            on_utterance=self._on_utterance_threadsafe,
            on_telemetry=self._on_telemetry_threadsafe,
            on_chunk=self._on_chunk_threadsafe,
        )

    # --- thread -> loop bridges ---------------------------------------------
    def _on_utterance_threadsafe(self, utt: Utterance) -> None:
        if self.loop:
            self.loop.call_soon_threadsafe(self.utt_queue.put_nowait, utt)

    def _on_telemetry_threadsafe(self, db: float) -> None:
        self.latest_db = db  # single float write; a periodic task broadcasts it

    def _on_chunk_threadsafe(self, chunk: bytes) -> None:
        # Runs on the audio thread: Vosk inference happens here (cheap, grammar-
        # constrained), then hand any detection back to the event loop.
        phrase = self.wakeword.feed(chunk)
        if phrase and self.loop:
            self.loop.call_soon_threadsafe(self._handle_wake, phrase)

    def _handle_wake(self, phrase: str) -> None:
        # On the loop thread now; safe to schedule the async engage/disengage.
        if phrase == "hello vox":
            asyncio.ensure_future(self.engage())
        elif phrase == "bye vox":
            asyncio.ensure_future(self.disengage())

    # --- state machine -------------------------------------------------------
    async def _set_state(self, state: str) -> None:
        self.state = state
        await self.ws.broadcast({"event": "state", "state": state})

    async def engage(self) -> None:
        if self.state == ENGAGED:
            return
        self.audio.set_enabled(True)
        await self._set_state(ENGAGED)
        await self._log("INGESTION_PIPELINE: Acoustic buffer hot. Parakeet transducer spun up.")

    async def disengage(self) -> None:
        self.audio.set_enabled(False)
        await self._set_state(DORMANT)
        await self._log("INGESTION_PIPELINE: Acoustic buffer cleared. Returning to dormancy.")

    async def _on_command(self, cmd: str) -> None:
        if cmd == "engage":
            await self.engage()
        elif cmd == "disengage":
            await self.disengage()

    async def _on_connect(self, websocket) -> None:
        # Bring a freshly-connected UI up to date.
        await websocket.send(_json({"event": "state", "state": self.state}))

    # --- logging helper ------------------------------------------------------
    async def _log(self, line: str) -> None:
        await self.ws.broadcast({"event": "log", "line": f"> [{_ts()}] {line}"})

    # --- background tasks ----------------------------------------------------
    async def _telemetry_loop(self) -> None:
        while True:
            self.current_multiplier = config.multiplier_for_db(self.latest_db)
            await self.ws.broadcast({
                "event": "telemetry",
                "db": round(self.latest_db, 1),
                "multiplier": float(self.current_multiplier),
                # Completely fake metric for visual intimidation (see design.md).
                "tensor_loss": round(0.004 + random.uniform(-0.0005, 0.0005), 4),
            })
            await asyncio.sleep(0.1)

    async def _process_loop(self) -> None:
        while True:
            utt = await self.utt_queue.get()
            if self.state == DORMANT:
                continue
            await self._handle_utterance(utt)

    async def _handle_utterance(self, utt: Utterance) -> None:
        loop = asyncio.get_running_loop()
        prev = self.state
        await self._set_state(PROCESSING)
        try:
            text = await loop.run_in_executor(None, self.stt.transcribe, utt.wav_path)
            if not text:
                await self._log("TRANSDUCER_NODE: (silence / no transcription)")
                return
            await self._log(f'TRANSDUCER_NODE: Target transcribed -> "{text}"')

            res = resolve(text)
            if res.rejected:
                await self._log(f"SEMANTIC_GATEWAY: REJECTED ({res.reason}). Single-character paradigm enforced.")
                return

            key = res.key
            if res.route_to_llm:
                key = await loop.run_in_executor(None, self.gateway.resolve_symbol, text)
                await self._log(f'SEMANTIC_GATEWAY: Resolved JSON schema -> {{"key": "{key}"}}')
            else:
                await self._log(f'SEMANTIC_GATEWAY: Local dict hit -> {{"key": "{key}"}} ({res.reason})')

            if not key:
                await self._log("SEMANTIC_GATEWAY: no key resolved.")
                return

            multiplier = config.multiplier_for_db(utt.peak_db)
            await loop.run_in_executor(None, inject, key, multiplier)
            await self._log(
                f"OS_NATIVE_DRIVER: Injecting interrupt payload '{key}' x{multiplier} "
                f"(peak {utt.peak_db:.0f} dB)... SUCCESS."
            )
            await self.ws.broadcast({"event": "typed", "key": key, "multiplier": multiplier})
        finally:
            if prev == ENGAGED and self.state == PROCESSING:
                await self._set_state(ENGAGED)

    # --- lifecycle -----------------------------------------------------------
    async def run(self) -> None:
        self.loop = asyncio.get_running_loop()
        print("[vox] starting STT bridge (loading Parakeet)...")
        await self.loop.run_in_executor(None, self.stt.start)
        print("[vox] STT ready. Starting audio capture + WebSocket bridge on "
              f"ws://{config.WS_HOST}:{config.WS_PORT}")
        await self.ws.start()
        self.audio.start()

        if self.start_engaged:
            await self.engage()
        else:
            await self._set_state(DORMANT)

        await asyncio.gather(self._telemetry_loop(), self._process_loop())


def _json(obj: dict) -> str:
    import json
    return json.dumps(obj)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start-engaged", action="store_true",
                    help="Skip DORMANT and start hot (for core-loop testing).")
    args = ap.parse_args()

    orch = Orchestrator(start_engaged=args.start_engaged)
    try:
        asyncio.run(orch.run())
    except KeyboardInterrupt:
        print("\n[vox] shutting down.")
    finally:
        orch.audio.stop()
        orch.stt.stop()


if __name__ == "__main__":
    main()

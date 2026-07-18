"""Offline self-test for the non-audio parts of the core loop.

Exercises the resolver table, the STT bridge (via a sample WAV through the --serve
subprocess), and the Ollama gateway on a symbol. No microphone required.
Run: python selftest.py
"""
from __future__ import annotations

from pathlib import Path

import config
from gateway import get_gateway
from resolver import resolve
from stt import SttBridge

REPO = Path(config.REPO_ROOT)
SAMPLES = REPO / "stt-bridge" / "samples"


def test_resolver() -> None:
    print("\n=== resolver ===")
    cases = [
        "Press the letter A.",
        "Press B",
        "press the number five",
        "press alpha",
        "Press the exclamation point.",
        "press the dollar sign",
        "type hello world please",   # should be rejected (sentence)
        "",
    ]
    for c in cases:
        r = resolve(c)
        verdict = (
            f"key={r.key!r}" if r.key
            else ("LLM" if r.route_to_llm else ("REJECT" if r.rejected else "none"))
        )
        print(f"  {c!r:40} -> {verdict:12} ({r.reason})")


def test_stt() -> None:
    print("\n=== stt bridge (--serve) ===")
    bridge = SttBridge()
    bridge.start()
    for wav in ["press_a.wav", "press_excl.wav", "hello_vox.wav"]:
        p = SAMPLES / wav
        if p.exists():
            print(f"  {wav:16} -> {bridge.transcribe(p)!r}")
    bridge.stop()


def test_gateway() -> None:
    print("\n=== ollama gateway (symbol) ===")
    gw = get_gateway()
    print(f"  route = {gw.name}, model = {getattr(gw, 'model', '?')}")
    for text in ["Press the exclamation point.", "press the dollar sign", "press the ampersand"]:
        try:
            key = gw.resolve_symbol(text)
            print(f"  {text!r:40} -> {key!r}")
        except Exception as e:
            print(f"  {text!r:40} -> ERROR {e}")


if __name__ == "__main__":
    test_resolver()
    test_stt()
    test_gateway()
    print("\n[selftest] done.")

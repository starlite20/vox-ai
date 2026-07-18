"""Semantic gateway — the "billion-parameter reasoning for a keystroke" hop.

Only symbols/punctuation reach this (see resolver.py). Ollama (gemma:2b) is primary
and the ONLY path the live demo depends on. Fireworks AI is a secondary, opportunistic
fallback: fully implemented so the product *looks* complete, but never called during the
demo unless explicitly routed AND a key is configured.
"""
from __future__ import annotations

import json
import re

import requests

import config

_KEY_RE = re.compile(r'"key"\s*:\s*"(.*?)"')


def _extract_key(text: str) -> str | None:
    """Pull the single character out of a (possibly messy) {"key": "?"} response."""
    text = text.strip()
    try:
        obj = json.loads(text)
        if isinstance(obj, dict) and "key" in obj:
            k = str(obj["key"])
            return k if k else None
    except json.JSONDecodeError:
        pass
    m = _KEY_RE.search(text)
    if m:
        return m.group(1) or None
    return None


class OllamaGateway:
    name = "ollama"

    def __init__(self, url: str | None = None, model: str | None = None):
        self.url = (url or config.OLLAMA_URL).rstrip("/")
        self.model = model or config.OLLAMA_MODEL

    def resolve_symbol(self, transcript: str) -> str | None:
        prompt = config.SYSTEM_PROMPT_TEMPLATE.format(transcribed_text=transcript)
        resp = requests.post(
            f"{self.url}/api/generate",
            json={
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "format": "json",       # coerce a JSON object out of the model
                "options": {"temperature": 0},
            },
            timeout=30,
        )
        resp.raise_for_status()
        return _extract_key(resp.json().get("response", ""))


class FireworksGateway:
    """Secondary path. OpenAI-compatible. NEVER used in the live demo."""

    name = "fireworks"

    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key or config.FIREWORKS_API_KEY
        self.model = model or config.FIREWORKS_MODEL

    def resolve_symbol(self, transcript: str) -> str | None:
        if not self.api_key:
            raise RuntimeError("Fireworks route selected but no API key configured")
        prompt = config.SYSTEM_PROMPT_TEMPLATE.format(transcribed_text=transcript)
        resp = requests.post(
            "https://api.fireworks.ai/inference/v1/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0,
                "response_format": {"type": "json_object"},
            },
            timeout=30,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        return _extract_key(content)


def get_gateway(route: str | None = None):
    """Factory. Ollama is always the safe default; Fireworks only if explicitly routed."""
    route = (route or config.LLM_ROUTE).lower()
    if route == "fireworks" and config.FIREWORKS_API_KEY:
        return FireworksGateway()
    return OllamaGateway()

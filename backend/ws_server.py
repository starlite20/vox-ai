"""Local WebSocket bridge on :8080.

Broadcasts event frames to the Electron overlay + settings windows:
  {"event":"state","state":"DORMANT|ENGAGED|PROCESSING"}
  {"event":"typed","key":"a","multiplier":3}
  {"event":"telemetry","db":42.4,"multiplier":1.0,"tensor_loss":0.0041}
  {"event":"log","line":"..."}

Also accepts inbound control from the UI/tray:
  {"cmd":"engage"} / {"cmd":"disengage"}
"""
from __future__ import annotations

import asyncio
import json
from typing import Awaitable, Callable

import websockets

from config import WS_HOST, WS_PORT


class WsServer:
    def __init__(
        self,
        on_command: Callable[[str], Awaitable[None]] | None = None,
        on_connect: Callable[[object], Awaitable[None]] | None = None,
    ):
        self.clients: set = set()
        self.on_command = on_command
        self.on_connect = on_connect
        self._server = None

    async def _handler(self, websocket) -> None:
        self.clients.add(websocket)
        try:
            if self.on_connect:
                await self.on_connect(websocket)
            async for raw in websocket:
                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                cmd = msg.get("cmd")
                if cmd and self.on_command:
                    await self.on_command(cmd)
        except websockets.ConnectionClosed:
            pass
        finally:
            self.clients.discard(websocket)

    async def start(self) -> None:
        self._server = await websockets.serve(self._handler, WS_HOST, WS_PORT)

    async def broadcast(self, frame: dict) -> None:
        if not self.clients:
            return
        payload = json.dumps(frame)
        results = await asyncio.gather(
            *(c.send(payload) for c in list(self.clients)),
            return_exceptions=True,
        )
        # Drop clients that errored.
        for c, r in zip(list(self.clients), results):
            if isinstance(r, Exception):
                self.clients.discard(c)

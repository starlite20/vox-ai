"""Native keystroke injection via PyAutoGUI.

The resolved key is injected `multiplier` times (Priority-2 frustration multiplier).
We use pyautogui.write() rather than press() because write() handles shifted symbols
('!', '&', '$', ...) correctly, whereas press() only accepts key *names*.

CRITICAL: this only lands in the user's target window because the Electron overlay is
shown with showInactive() and never takes OS keyboard focus. Nothing to do here for that
— it's the frontend's responsibility — but it's why injection works.
"""
from __future__ import annotations

import pyautogui

# No failsafe: moving the mouse to a corner shouldn't abort dictation.
pyautogui.FAILSAFE = False


def inject(key: str, multiplier: int = 1) -> None:
    if not key:
        return
    for _ in range(max(1, multiplier)):
        pyautogui.write(key)

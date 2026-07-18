"""Key resolver — turns a transcript into a single keystroke (or routes to the LLM).

Design per docs/build-prompt.md: hardcode a-z / 0-9 (no LLM round-trip for the
common case) and ONLY spend "billion-parameter reasoning" on symbols/punctuation,
where the joke actually pays off.

Enforces the single-character paradigm (PRD Metric 4): a fluid sentence like
"type hello world" is rejected, not typed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# Spoken number words -> digit.
NUMBER_WORDS = {
    "zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
}

# NATO / common phonetic spellings -> letter, so "press alpha" also works.
PHONETIC = {
    "alpha": "a", "bravo": "b", "charlie": "c", "delta": "d", "echo": "e",
    "foxtrot": "f", "golf": "g", "hotel": "h", "india": "i", "juliet": "j",
    "kilo": "k", "lima": "l", "mike": "m", "november": "n", "oscar": "o",
    "papa": "p", "quebec": "q", "romeo": "r", "sierra": "s", "tango": "t",
    "uniform": "u", "victor": "v", "whiskey": "w", "xray": "x", "x-ray": "x",
    "yankee": "y", "zulu": "z",
}

# Filler tokens we strip before looking for the actual target.
FILLER = {"press", "the", "key", "letter", "number", "digit", "please", "a"}
# ("a" is filler-ambiguous: "press the letter a" vs "press a". We special-case it below.)

# Words that signal a symbol/punctuation request -> route to the LLM.
SYMBOL_HINTS = {
    "exclamation", "mark", "point", "question", "ampersand", "dollar", "sign",
    "percent", "asterisk", "star", "hash", "hashtag", "pound", "at", "sign",
    "period", "dot", "comma", "colon", "semicolon", "quote", "apostrophe",
    "dash", "hyphen", "minus", "plus", "equals", "slash", "backslash", "pipe",
    "tilde", "caret", "underscore", "bracket", "brace", "parenthesis", "paren",
    "space", "tab", "enter", "return", "backspace", "symbol", "punctuation",
    "less", "greater", "than",
}


@dataclass
class Resolution:
    key: str | None          # the resolved single character, if solved locally
    route_to_llm: bool       # if True, hand `text` to the semantic gateway
    rejected: bool           # if True, violated the single-character paradigm
    text: str                # original transcript
    reason: str              # short human-readable note for the execution log


_WORD_RE = re.compile(r"[a-z0-9]+")


def resolve(transcript: str) -> Resolution:
    raw = transcript.strip()
    low = raw.lower()
    tokens = _WORD_RE.findall(low)

    if not tokens:
        return Resolution(None, False, True, raw, "empty transcript")

    # Symbol request anywhere -> the LLM earns its keep.
    if any(t in SYMBOL_HINTS for t in tokens):
        return Resolution(None, True, False, raw, "symbol -> semantic gateway")

    # Strip filler, but keep a note of whether the phrase was "press the letter X"
    # style (which lets a bare "a"/"i" survive as the real target).
    scaffolded = ("letter" in tokens) or ("number" in tokens) or ("digit" in tokens)
    meaningful = [t for t in tokens if t not in FILLER]

    # If stripping filler removed everything, the target may have been "a"/"i"
    # (which we treat as filler by default). Recover it when scaffolded.
    if not meaningful and scaffolded:
        for t in reversed(tokens):
            if t not in {"press", "the", "letter", "number", "digit", "key", "please"}:
                meaningful = [t]
                break

    if not meaningful:
        return Resolution(None, False, True, raw, "no target after filler")

    # Take the LAST meaningful token as the target (the letter/number is spoken last).
    target = meaningful[-1]

    # More than one meaningful token that isn't a known symbol => a sentence.
    if len(meaningful) > 1:
        return Resolution(None, False, True, raw, "sentence rejected (single-char only)")

    # Single character: letter or digit.
    if len(target) == 1 and (target.isalpha() or target.isdigit()):
        return Resolution(target, False, False, raw, "local dict")

    # Number word / phonetic word.
    if target in NUMBER_WORDS:
        return Resolution(NUMBER_WORDS[target], False, False, raw, "number word")
    if target in PHONETIC:
        return Resolution(PHONETIC[target], False, False, raw, "phonetic")

    # A single unrecognized word: could be a spelled-out symbol the model wrote
    # oddly. Let the LLM try rather than silently drop it.
    return Resolution(None, True, False, raw, "unrecognized -> semantic gateway")

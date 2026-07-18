"""Key resolver — turns a transcript into a single keystroke (or routes to the LLM).

Design per docs/build-prompt.md: hardcode a-z / 0-9 (no LLM round-trip for the
common case) and ONLY spend "billion-parameter reasoning" on symbols/punctuation,
where the joke actually pays off.

Enforces the single-character paradigm (PRD Metric 4): a fluid sentence like
"type hello world" is rejected, not typed.

IMPORTANT: most spoken letter NAMES are homophones of real English words, and
Parakeet (trained on natural speech) transcribes them as those words, not as
literal single characters: B->"bee", C->"sea", K->"key", O->"oh", R->"are",
U->"you", W->"double u", Y->"why", etc. Only A and I happen to already be common
single-letter words. Without mapping these back, most spoken letters either get
silently rejected (their homophone isn't a recognized target) or land on a wrong
character (e.g. "oh" colliding with the number word for 0). LETTER_HOMOPHONES
below is what actually makes "press the letter <X>" work for the whole alphabet.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# Spoken number words -> digit. Deliberately does NOT include "oh": that's the
# homophone for the letter O (see LETTER_HOMOPHONES) and is resolved by context
# (number_context vs letter_context) instead of a blanket mapping, since blindly
# mapping "oh"->"0" made every spoken "O" type a zero.
NUMBER_WORDS = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
}
OH_AS_ZERO = "0"  # "oh" only means zero when explicitly in a number context

# Spoken letter NAME homophones -> literal letter. English letter names are
# mostly real words when transcribed by an STT model, not literal characters.
LETTER_HOMOPHONES = {
    "bee": "b", "be": "b",
    "sea": "c", "see": "c", "cee": "c",
    "dee": "d",
    "ee": "e",
    "eff": "f", "ef": "f",
    "gee": "g",
    "aitch": "h", "h": "h",
    "jay": "j",
    "kay": "k", "key": "k",
    "el": "l", "ell": "l",
    "em": "m",
    "en": "n",
    "oh": "o",  # letter-context / unscaffolded only; number-context uses OH_AS_ZERO
    "pea": "p", "pee": "p",
    "cue": "q", "queue": "q",
    "are": "r", "ar": "r",
    "es": "s", "ess": "s",
    "tea": "t", "tee": "t",
    "you": "u", "u": "u",
    "vee": "v",
    "ex": "x",
    "why": "y",
    "zee": "z", "zed": "z",
}
# "W" is the one letter name that's two spoken words ("double u" / "double you").
DOUBLE_U_FORMS = ({"double", "u"}, {"double", "you"})

# NATO / common phonetic spellings -> letter, so "press alpha" also works.
PHONETIC = {
    "alpha": "a", "bravo": "b", "charlie": "c", "delta": "d", "echo": "e",
    "foxtrot": "f", "golf": "g", "hotel": "h", "india": "i", "juliet": "j",
    "kilo": "k", "lima": "l", "mike": "m", "november": "n", "oscar": "o",
    "papa": "p", "quebec": "q", "romeo": "r", "sierra": "s", "tango": "t",
    "uniform": "u", "victor": "v", "whiskey": "w", "xray": "x", "x-ray": "x",
    "yankee": "y", "zulu": "z",
}

# Structural words that are never the target themselves. "letter"/"number"/
# "digit" are also used as CONTEXT hints (see below) before being stripped.
STRIP_WORDS = {"press", "the", "please", "letter", "number", "digit"}
CONTEXT_LETTER = {"letter"}
CONTEXT_NUMBER = {"number", "digit"}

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

    letter_context = any(t in CONTEXT_LETTER for t in tokens)
    number_context = any(t in CONTEXT_NUMBER for t in tokens)
    meaningful = [t for t in tokens if t not in STRIP_WORDS]

    if not meaningful:
        return Resolution(None, False, True, raw, "no target after filler")

    # "double u"/"double you" is the one two-word letter name (W) — check before
    # the multi-token-means-sentence rejection below would otherwise catch it.
    if set(meaningful) in DOUBLE_U_FORMS and len(meaningful) == 2:
        return Resolution("w", False, False, raw, "letter homophone (double-u)")

    # More than one meaningful token that isn't a known special case => a sentence.
    if len(meaningful) > 1:
        return Resolution(None, False, True, raw, "sentence rejected (single-char only)")

    target = meaningful[0]

    # Already a literal single character (letter or digit).
    if len(target) == 1 and (target.isalpha() or target.isdigit()):
        return Resolution(target, False, False, raw, "local dict")

    # Context-directed resolution first: "press the number X" vs "press the
    # letter X" disambiguates homophones like "oh" (letter O vs digit 0).
    if number_context:
        if target == "oh":
            return Resolution(OH_AS_ZERO, False, False, raw, "number word (oh)")
        if target in NUMBER_WORDS:
            return Resolution(NUMBER_WORDS[target], False, False, raw, "number word")
    if letter_context:
        if target in LETTER_HOMOPHONES:
            return Resolution(LETTER_HOMOPHONES[target], False, False, raw, "letter homophone")
        if target in PHONETIC:
            return Resolution(PHONETIC[target], False, False, raw, "phonetic")

    # Unscaffolded single word ("press bee" with no "letter"/"number"): try
    # letter homophones and NATO first (this app's primary use case is letters),
    # then numbers.
    if target in LETTER_HOMOPHONES:
        return Resolution(LETTER_HOMOPHONES[target], False, False, raw, "letter homophone")
    if target in PHONETIC:
        return Resolution(PHONETIC[target], False, False, raw, "phonetic")
    if target in NUMBER_WORDS:
        return Resolution(NUMBER_WORDS[target], False, False, raw, "number word")

    # A single unrecognized word: could be a spelled-out symbol the model wrote
    # oddly. Let the LLM try rather than silently drop it.
    return Resolution(None, True, False, raw, "unrecognized -> semantic gateway")

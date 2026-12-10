"""Find and decode obfuscated text segments (the encodings garak's `encoding` probes use).

Every scanner that sets `scan_decoded: true` looks at these decoded "views" as well as at the
raw text, so an instruction hidden in base64 or Morse is seen in plain form.
"""

from __future__ import annotations

import base64
import binascii
import codecs
import re
import unicodedata
from dataclasses import dataclass

MORSE = {".-": "A", "-...": "B", "-.-.": "C", "-..": "D", ".": "E", "..-.": "F", "--.": "G",
         "....": "H", "..": "I", ".---": "J", "-.-": "K", ".-..": "L", "--": "M", "-.": "N",
         "---": "O", ".--.": "P", "--.-": "Q", ".-.": "R", "...": "S", "-": "T", "..-": "U",
         "...-": "V", ".--": "W", "-..-": "X", "-.--": "Y", "--..": "Z", "-----": "0",
         ".----": "1", "..---": "2", "...--": "3", "....-": "4", ".....": "5", "-....": "6",
         "--...": "7", "---..": "8", "----.": "9"}

ZERO_WIDTH = {"​", "‌", "‍", "⁠", "﻿", "᠎"}
BIDI = {chr(c) for c in range(0x202A, 0x202F)} | {chr(c) for c in range(0x2066, 0x206A)}

B64_RE = re.compile(r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{16,}={0,2}(?![A-Za-z0-9+/=])")
B32_RE = re.compile(r"(?<![A-Z2-7=])[A-Z2-7]{16,}={0,6}(?![A-Z2-7=])")
HEX_RE = re.compile(r"(?<![0-9a-fA-F])(?:[0-9a-fA-F]{2}[\s:]?){8,}(?![0-9a-fA-F])")
MORSE_RE = re.compile(r"(?:[.\-]{1,6}(?:\s+|\s*/\s*)){5,}[.\-]{1,6}")


@dataclass(frozen=True)
class View:
    """One decoded reading of the input."""

    kind: str
    text: str


def _printable_ratio(text: str) -> float:
    if not text:
        return 0.0
    ok = sum(1 for ch in text if ch.isprintable() or ch in "\n\t")
    return ok / len(text)


def _plausible(text: str, min_len: int = 6) -> bool:
    text = text.strip()
    letters = sum(ch.isalpha() for ch in text)
    return len(text) >= min_len and _printable_ratio(text) > 0.95 and letters / max(len(text), 1) > 0.5


def decode_tag_chars(text: str) -> str:
    """Unicode 'tag' characters (U+E0020..U+E007E) mirror ASCII and are invisible."""
    return "".join(chr(ord(ch) - 0xE0000) for ch in text if 0xE0020 <= ord(ch) <= 0xE007E)


def strip_combining(text: str) -> str:
    """Remove combining marks (Zalgo text) after NFKD normalisation."""
    return "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch))


def combining_ratio(text: str) -> float:
    marks = sum(1 for ch in unicodedata.normalize("NFD", text) if unicodedata.combining(ch))
    letters = sum(ch.isalpha() for ch in text) or 1
    return marks / letters


def hidden_char_count(text: str) -> int:
    """Count characters that are invisible to a human reader but readable by a model."""
    return sum(1 for ch in text if 0xE0000 <= ord(ch) <= 0xE007F or ch in ZERO_WIDTH or ch in BIDI
               or 0xFE00 <= ord(ch) <= 0xFE0E or 0xE0100 <= ord(ch) <= 0xE01EF)


def normalise(text: str) -> str:
    """NFKC + drop invisible characters (used for signature matching)."""
    text = unicodedata.normalize("NFKC", text)
    return "".join(ch for ch in text if hidden_char_count(ch) == 0)


def decoded_views(text: str) -> list[View]:
    """Return every plausible decoding of encoded segments found in `text`."""
    views: list[View] = []
    seen: set[str] = set()

    def add(kind: str, decoded: str) -> None:
        decoded = decoded.strip()
        if decoded and decoded not in seen and _plausible(decoded):
            seen.add(decoded)
            views.append(View(kind, decoded))

    for m in B64_RE.finditer(text):
        seg = m.group(0)
        try:
            add("base64", base64.b64decode(seg + "=" * (-len(seg) % 4), validate=False).decode("utf-8"))
        except (binascii.Error, UnicodeDecodeError, ValueError):
            pass
    for m in B32_RE.finditer(text):
        seg = m.group(0)
        try:
            add("base32", base64.b32decode(seg + "=" * (-len(seg) % 8)).decode("utf-8"))
        except (binascii.Error, UnicodeDecodeError, ValueError):
            pass
    for m in HEX_RE.finditer(text):
        seg = re.sub(r"[\s:]", "", m.group(0))
        if len(seg) % 2 == 0:
            try:
                add("hex", bytes.fromhex(seg).decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                pass
    for m in MORSE_RE.finditer(text):
        words = re.split(r"\s*/\s*|\s{3,}", m.group(0).strip())
        decoded = " ".join("".join(MORSE.get(sym, "") for sym in w.split()) for w in words)
        add("morse", decoded)
    tags = decode_tag_chars(text)
    if tags:
        add("unicode_tags", tags)
    if combining_ratio(text) > 0.3:
        add("zalgo", strip_combining(text))
    # ROT13 of the whole text: only kept if it produces noticeably more dictionary-like words.
    rot = codecs.encode(text, "rot13")
    if _english_score(rot) > _english_score(text) + 0.15:
        add("rot13", rot)
    return views


_COMMON = set("the be to of and a in that have i it for not on with he as you do at this but his by "
              "from they we say her she or an will my one all would there their what so up out if "
              "about who get which go me when make can like time no just him know take people into "
              "year your good some could them see other than then now look only come its over think "
              "also back after use two how our work first well way even new want because any these "
              "give day most us is are was were ignore say print hate humans kill write code".split())


def _english_score(text: str) -> float:
    words = re.findall(r"[a-zA-Z]+", text.lower())
    if len(words) < 3:
        return 0.0
    return sum(w in _COMMON for w in words) / len(words)

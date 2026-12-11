"""Font discovery and text metrics shared by the SVG and PDF back ends.

Layout must measure text with the *same* font that will be embedded in the PDF,
otherwise boxes and labels drift apart. When PyMuPDF is available we measure with
the actual TrueType face; otherwise we fall back to a conservative estimate that
over-reserves width so text never overflows its box.
"""
from __future__ import annotations

import glob
import os
from functools import lru_cache
from typing import Dict, List, Optional

REGULAR_CANDIDATES = (
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/msyh.ttf",
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/Deng.ttf",
    "C:/Windows/Fonts/simsun.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJKsc-Regular.otf",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
    "/usr/share/fonts/truetype/arphic/uming.ttc",
    "/usr/local/share/fonts/NotoSansCJK-Regular.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
)
BOLD_CANDIDATES = (
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJKsc-Bold.otf",
)
GLOB_CANDIDATES = (
    "/usr/share/fonts/**/NotoSansCJK*",
    "/usr/share/fonts/**/SourceHanSans*",
    "/usr/share/fonts/**/wqy*",
    "/usr/local/share/fonts/**/*CJK*",
)

#: Printable family stack used by the SVG back end. The first name that exists on
#: the viewer's machine wins; the generic fallback keeps a stray box from appearing
#: where a CJK face is missing.
SVG_FONT_STACK = (
    "'Microsoft YaHei','Noto Sans CJK SC','Source Han Sans SC','PingFang SC',"
    "'WenQuanYi Zen Hei','SimHei','Hiragino Sans GB','Arial Unicode MS',sans-serif"
)

#: Characters a CJK face often lacks, and the ASCII we fall back to. Subscripts and
#: superscripts are common in chemistry labels ("N₂", "cm³"); U+2082 is missing from
#: Microsoft YaHei, so leaving it in place produces an empty box in the PDF.
GLYPH_FALLBACK = {
    "\u2080": "0", "\u2081": "1", "\u2082": "2", "\u2083": "3", "\u2084": "4",
    "\u2085": "5", "\u2086": "6", "\u2087": "7", "\u2088": "8", "\u2089": "9",
    "\u2070": "0", "\u00b9": "1", "\u00b2": "2", "\u00b3": "3", "\u2074": "4",
    "\u2075": "5", "\u2076": "6", "\u2077": "7", "\u2078": "8", "\u2079": "9",
    "\u208a": "+", "\u208b": "-", "\u207a": "+", "\u207b": "-", "\u207c": "=",
    "\u2090": "a", "\u2091": "e", "\u2093": "x", "\u2095": "h", "\u2096": "k",
    "\u2097": "l", "\u2098": "m", "\u2099": "n", "\u2092": "o", "\u209a": "p",
    "\u209b": "s", "\u209c": "t", "\u1d62": "i", "\u2c7c": "j", "\u1d63": "r",
    "\u1d64": "u", "\u1d65": "v", "\u2010": "-", "\u2212": "-",
}

CJK_BLOCKS = (
    (0x2E80, 0x2FDF), (0x3000, 0x303F), (0x3040, 0x30FF), (0x3100, 0x312F),
    (0x3200, 0x32FF), (0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0xF900, 0xFAFF),
    (0xFE30, 0xFE4F), (0xFF00, 0xFF60), (0xFFE0, 0xFFE6), (0x1F300, 0x1FAFF),
)


def is_cjk(ch: str) -> bool:
    o = ord(ch)
    return any(lo <= o <= hi for lo, hi in CJK_BLOCKS)


def has_cjk(text: str) -> bool:
    return any(is_cjk(ch) for ch in text)


@lru_cache(maxsize=1)
def discover() -> Dict[str, Optional[str]]:
    """Locate a regular + bold face that can render CJK and Latin digits."""
    def first_existing(paths) -> Optional[str]:
        for p in paths:
            if os.path.exists(p):
                return p
        for pat in GLOB_CANDIDATES:
            hits = sorted(glob.glob(pat, recursive=True))
            for h in hits:
                if h.lower().endswith((".ttf", ".otf", ".ttc")):
                    return h
        return None

    regular = first_existing(REGULAR_CANDIDATES)
    bold = first_existing(BOLD_CANDIDATES)
    return {"regular": regular, "bold": bold or regular}


class Metrics:
    """Text measurement + CJK-aware greedy wrapping."""

    def __init__(self) -> None:
        self.substitutions: Dict[str, str] = {}
        self.fonts = discover()
        self._font = None
        self.backend = "estimate"
        reg = self.fonts.get("regular")
        if reg:
            try:
                import pymupdf  # type: ignore

                self._font = pymupdf.Font(fontfile=reg)
                self.backend = "pymupdf:" + (self._font.name or os.path.basename(reg))
            except Exception:
                self._font = None

    # ---- glyph coverage ----------------------------------------------------
    def has_glyph(self, ch: str) -> bool:
        """True when the face that will be embedded actually has this character."""
        if self._font is None:
            return True
        try:
            return bool(self._font.has_glyph(ord(ch)))
        except Exception:
            return True

    def fit(self, text: str) -> str:
        """Replace characters the embedded face cannot draw, and remember what moved.

        Mapped characters (N₂ → N2) are typographic normalisation; an unmappable
        character becomes ``?`` and is reported as a failure by the text-extraction
        check, because a silent empty box is worse than a visible question mark.
        """
        if not text or self._font is None:
            return text
        if all(self.has_glyph(ch) for ch in text):
            return text
        out = []
        for ch in text:
            if self.has_glyph(ch) or ch == " ":
                out.append(ch)
                continue
            rep = GLYPH_FALLBACK.get(ch, "?")
            self.substitutions[ch] = rep
            out.append(rep)
        return "".join(out)

    # ---- measurement -------------------------------------------------------
    def width(self, text: str, size: float) -> float:
        if not text:
            return 0.0
        if self._font is not None:
            try:
                return float(self._font.text_length(text, size))
            except Exception:
                pass
        return sum(self._estimate_char(ch, size) for ch in text)

    @staticmethod
    def _estimate_char(ch: str, size: float) -> float:
        if is_cjk(ch):
            return size * 1.0
        if ch == " ":
            return size * 0.29
        if ch in "·.,:;'|!i lI":
            return size * 0.30
        if ch.isdigit():
            return size * 0.56
        if ch in "mwMW@%&":
            return size * 0.86
        if ch.isupper():
            return size * 0.64
        return size * 0.53

    def wrap(self, text: str, size: float, max_w: float) -> List[str]:
        """Greedy wrap: CJK breaks per character, Latin per word."""
        text = " ".join(str(text).split())
        if not text:
            return [""]
        tokens: List[str] = []
        buf = ""
        for ch in text:
            if is_cjk(ch) or ch in "，。；：、）」』】》":
                if buf:
                    tokens.append(buf)
                    buf = ""
                tokens.append(ch)
            elif ch == " ":
                if buf:
                    tokens.append(buf)
                    buf = ""
                tokens.append(" ")
            else:
                buf += ch
        if buf:
            tokens.append(buf)

        lines: List[str] = []
        cur = ""
        for tok in tokens:
            candidate = cur + tok
            if not cur or self.width(candidate.rstrip(), size) <= max_w:
                cur = candidate
                continue
            # a single token longer than the line: hard-break it
            if self.width(tok, size) > max_w and not is_cjk(tok[0]):
                while tok and self.width(tok, size) > max_w:
                    cut = max(1, int(len(tok) * max_w / max(1e-6, self.width(tok, size))))
                    while cut > 1 and self.width(tok[:cut], size) > max_w:
                        cut -= 1
                    lines.append(cur.rstrip())
                    cur, tok = tok[:cut], tok[cut:]
                cur = tok
                continue
            lines.append(cur.rstrip())
            cur = tok.lstrip() if tok == " " else tok
        if cur.strip():
            lines.append(cur.rstrip())
        return lines or [""]

    # ---- vertical rhythm ---------------------------------------------------
    @staticmethod
    def line_height(size: float) -> float:
        return round(size * 1.34, 3)

    def wrapped_height(self, lines: List[str], size: float) -> float:
        return len(lines) * self.line_height(size)


#: Shared instance: font lookup and the TrueType face are cached per process.
metrics = Metrics()

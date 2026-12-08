"""Team-name matching across ESPN, Kalshi and Polymarket."""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

_NOISE = {
    "fc", "cf", "afc", "fk", "sk", "nk", "sc", "ac", "as", "cd", "ud", "rc", "bk", "if", "kf",
    "club", "de", "the", "sv", "bv", "vfb", "tsg", "ss", "us", "ssc", "og", "ogc", "rcd", "ca",
    "calcio", "futbol", "football", "1899", "1909", "09", "04", "05",
}  # fmt: skip


def normalise(name: str) -> str:
    text = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    tokens = [t for t in text.split() if t not in _NOISE]
    return " ".join(tokens) or text.strip()


def similarity(a: str, b: str) -> float:
    """0-1 score. A name fully contained in the other counts as a strong match."""
    na, nb = normalise(a), normalise(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    ratio = SequenceMatcher(None, na, nb).ratio()
    ta, tb = set(na.split()), set(nb.split())
    if ta <= tb or tb <= ta:
        ratio = max(ratio, 0.9)
    return ratio

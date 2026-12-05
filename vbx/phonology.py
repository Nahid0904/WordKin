"""Read ARPAbet pronunciations (CMU format) and extract features.

A feature is a function: list of phones -> hashable value (or None).
Register new ones in FEATURES.
"""
from __future__ import annotations

import re
from typing import Callable, Dict, List, Optional

_VOWEL = re.compile(r"^[A-Z]{1,3}([012])$")
_PHONE_OK = re.compile(r"^[A-Z]{1,3}[012]?$")


def is_valid_phone(p: str) -> bool:
    return bool(_PHONE_OK.match(p))


def stress_digits(phones: List[str]) -> List[int]:
    """Stress digit of each vowel (= each syllable), in order."""
    out = []
    for p in phones:
        m = _VOWEL.match(p)
        if m:
            out.append(int(m.group(1)))
    return out


def n_syllables(phones: List[str]) -> int:
    return len(stress_digits(phones))


def stress_from_left(phones: List[str]) -> Optional[int]:
    """1-based syllable position of primary stress, counted from the word start."""
    for i, d in enumerate(stress_digits(phones)):
        if d == 1:
            return i + 1
    return None


def stress_from_right(phones: List[str]) -> Optional[int]:
    """Primary stress counted from the word end (1 = last syllable)."""
    s = stress_digits(phones)
    for i, d in enumerate(s):
        if d == 1:
            return len(s) - i
    return None


FEATURES: Dict[str, Callable[[List[str]], Optional[int]]] = {
    "stress_from_left": stress_from_left,
    "stress_from_right": stress_from_right,
}

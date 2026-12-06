"""Paths and pattern presets. Add new affix patterns to PATTERNS below."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("VBX_DATA", ROOT / "data"))
CMU_PATH = DATA_DIR / "cmudict.dict"
WIKT_JSONL = DATA_DIR / "kaikki-english.jsonl"
WIKT_DB = DATA_DIR / "wikt_en.sqlite"
MORPHYNET_PATH = DATA_DIR / "morphynet_eng_deriv.tsv"
CELEX_DIR = DATA_DIR / "celex"


@dataclass(frozen=True)
class Pattern:
    key: str
    label: str
    affix: str              # orthographic suffix, e.g. "able"
    feature: str            # name in phonology.FEATURES
    added_syllables: int    # rough default for the new word; editable in the UI
    note: str = ""
    example: str = ""       # shown to beginners, e.g. "predict, predictable"


# To add a pattern: add a line here. To track a new property (for example a
# vowel change), add a function to phonology.FEATURES and a rule to
# model.markedness (optional).
PATTERNS = {
    p.key: p
    for p in [
        Pattern("able", "English -able (stress)", "able", "stress_from_left", 2, example="predict, predictable"),
        Pattern("ive", "English -ive (stress)", "ive", "stress_from_left", 1, example="illustrate, illustrative"),
        Pattern("ion", "English -ion (stress)", "ion", "stress_from_left", 1, example="predict, prediction"),
        Pattern("ity", "English -ity (stress)", "ity", "stress_from_left", 2, example="able, ability"),
        Pattern("al", "English -al (stress)", "al", "stress_from_left", 1, example="remedy, remedial"),
        Pattern("ment", "English -ment (stress)", "ment", "stress_from_left", 1, example="agree, agreement"),
        Pattern("ize", "English -ize (stress)", "ize", "stress_from_left", 1, example="legal, legalize"),
        Pattern("ous", "English -ous (stress)", "ous", "stress_from_left", 1, example="glory, glorious"),
    ]
}

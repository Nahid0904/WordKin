"""Pronunciation lexicon (CMU Pronouncing Dictionary) with safe fallbacks."""
from __future__ import annotations

import bisect
import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from . import config
from .phonology import FEATURES, is_valid_phone, n_syllables

_VARIANT = re.compile(r"\(\d+\)$")


class Lexicon:
    def __init__(self, entries: Dict[str, List[List[str]]], source: str,
                 is_sample: bool = False, notes: Optional[List[str]] = None):
        self.entries = entries
        self.source = source
        self.is_sample = is_sample
        self.notes = notes or []
        self._sorted: Optional[List[str]] = None

    def __len__(self) -> int:
        return len(self.entries)

    def __contains__(self, word: str) -> bool:
        return word.lower() in self.entries

    def pron(self, word: str) -> Optional[List[str]]:
        prons = self.entries.get(word.lower())
        return prons[0] if prons else None

    def feature(self, word: str, name: str) -> Optional[int]:
        p = self.pron(word)
        if p is None or name not in FEATURES:
            return None
        return FEATURES[name](p)

    def feature_set(self, word: str, name: str) -> set:
        """Feature values over ALL listed pronunciations of a word (ambiguity check)."""
        fn = FEATURES.get(name)
        prons = self.entries.get(word.lower()) or []
        return {fn(p) for p in prons if fn and fn(p) is not None}

    def n_syl(self, word: str) -> Optional[int]:
        p = self.pron(word)
        return n_syllables(p) if p else None

    def suggest(self, word: str, n: int = 5) -> List[str]:
        """Close spellings for a word that was not found."""
        import difflib
        w = word.lower().strip()
        if len(w) < 3:
            return []
        pool = [c for c in self.with_prefix(w[:2], limit=100000) if abs(len(c) - len(w)) <= 2]
        return difflib.get_close_matches(w, pool, n=n, cutoff=0.75)

    def with_prefix(self, prefix: str, limit: int = 200) -> List[str]:
        """All words starting with prefix (fast, uses a sorted index)."""
        if self._sorted is None:
            self._sorted = sorted(self.entries)
        prefix = prefix.lower()
        lo = bisect.bisect_left(self._sorted, prefix)
        hi = bisect.bisect_right(self._sorted, prefix + "\uffff")
        return self._sorted[lo:min(hi, lo + limit)]


def parse_cmudict_text(lines: Iterable[str]) -> Dict[str, List[List[str]]]:
    """Parse cmudict text. Bad lines are skipped, never fatal."""
    entries: Dict[str, List[List[str]]] = {}
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith(";;;"):
            continue
        line = line.split(" #")[0].strip()
        parts = line.split()
        if len(parts) < 2:
            continue
        word = _VARIANT.sub("", parts[0]).lower()
        phones = parts[1:]
        if not all(is_valid_phone(p) for p in phones):
            continue
        entries.setdefault(word, []).append(phones)
    return entries


# Tiny hand-written sample so the app runs with no downloads. These values are
# ONLY for testing the code. Do not cite them as data; use the real CMU file.
_SAMPLE = """
illustrate IH1 L AH0 S T R EY2 T
illustrative IH0 L AH1 S T R AH0 T IH0 V
illustration IH2 L AH0 S T R EY1 SH AH0 N
remedy R EH1 M AH0 D IY0
remedial R IH0 M IY1 D IY0 AH0 L
remediable R IH0 M IY1 D IY0 AH0 B AH0 L
compare K AH0 M P EH1 R
comparable K AA1 M P ER0 AH0 B AH0 L
comparison K AH0 M P EH1 R AH0 S AH0 N
comparative K AH0 M P EH1 R AH0 T IH0 V
admire AH0 D M AY1 ER0
admirable AE1 D M ER0 AH0 B AH0 L
admiration AE2 D M ER0 EY1 SH AH0 N
predict P R IH0 D IH1 K T
predictable P R IH0 D IH1 K T AH0 B AH0 L
prediction P R IH0 D IH1 K SH AH0 N
predictive P R IH0 D IH1 K T IH0 V
defend D IH0 F EH1 N D
defendable D IH0 F EH1 N D AH0 B AH0 L
parody P EH1 R AH0 D IY0
reason R IY1 Z AH0 N
reasonable R IY1 Z AH0 N AH0 B AH0 L
""".strip().splitlines()


def sample_lexicon() -> Lexicon:
    return Lexicon(parse_cmudict_text(_SAMPLE), "built-in SAMPLE (22 words, for testing only)",
                   is_sample=True)


def load_lexicon(path: Optional[Path] = None) -> Lexicon:
    """Try: given path -> data/cmudict.dict -> `cmudict` pip package -> sample."""
    notes: List[str] = []
    candidates = [Path(path)] if path else [config.CMU_PATH]
    for p in candidates:
        if p.exists():
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    entries = parse_cmudict_text(f)
                if len(entries) >= 1000:
                    return Lexicon(entries, f"CMU Pronouncing Dictionary ({p.name})", notes=notes)
                notes.append(f"{p} had only {len(entries)} usable entries; ignored.")
            except Exception as e:  # noqa: BLE001
                notes.append(f"Could not read {p}: {e}")
    try:
        import cmudict  # type: ignore
        entries = {w.lower(): [list(x) for x in prons] for w, prons in cmudict.dict().items()}
        if len(entries) >= 1000:
            return Lexicon(entries, "CMU Pronouncing Dictionary (pip package `cmudict`)", notes=notes)
    except Exception as e:  # noqa: BLE001
        notes.append(f"`cmudict` package not available ({type(e).__name__}).")
    lex = sample_lexicon()
    lex.notes = notes + ["Using the tiny built-in sample. Run scripts/download_data.py."]
    return lex

"""Optional loader for LDC CELEX2 English files (english/epw/epw.cd, english/eml/eml.cd).

Standard CELEX2 English EPW field layout (1-based -> 0-based):
  1 (0): IdNum       2 (1): Word       3 (2): Cob        4 (3): IdNumLemma   5 (4): PronCnt
  Repeating 4-field groups per pronunciation (k = 0, 1, ...):
    6 + 4k (5 + 4k): PronStatus
    7 + 4k (6 + 4k): PhonStrsDISC  (hyphen-delimited syllables; ' = primary, " = secondary)
    8 + 4k (7 + 4k): PhonCVBr
    9 + 4k (8 + 4k): PhonSylBCLX   (bracketed syllables [syl]; ' = primary, " = secondary)

CELEX2 licensing notice: CELEX2 is distributed under an LDC licence; do not redistribute raw CELEX2 data.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional


def _parse_disc_stress(disc: str) -> Optional[List[int]]:
    """Parse CELEX PhonStrsDISC (hyphen-delimited syllables with ' primary, \" secondary)."""
    s = (disc or "").strip()
    if not s or " " in s:
        return None
    syls = [p for p in s.split("-") if p]
    if not syls:
        return None
    digits = [1 if "'" in sy else (2 if '"' in sy else 0) for sy in syls]
    if len(digits) == 1:
        return [1]
    return digits if 1 in digits else None


def _parse_bclx_stress(bclx: str) -> Optional[List[int]]:
    """Parse CELEX PhonSylBCLX ([syl] brackets with ' primary, \" secondary)."""
    s = (bclx or "").strip()
    if not s:
        return None
    syls = re.findall(r"['\"]?\[[^\]]+\]", s)
    if not syls:
        return None
    digits = [1 if "'" in sy else (2 if '"' in sy else 0) for sy in syls]
    if len(digits) == 1:
        return [1]
    return digits if 1 in digits else None


class CelexIndex:
    """Reads CELEX2 English phonology (epw.cd) and morphology (eml.cd) when locally installed."""

    def __init__(self, celex_dir: Path):
        self.dir = Path(celex_dir)
        self.stress: Dict[str, List[List[int]]] = {}
        self.analyses: Dict[str, List[List[str]]] = {}
        self._load_phonology()
        self._load_morphology()

    def _find_file(self, subdir: str, stem: str) -> Optional[Path]:
        candidates = [
            self.dir / "english" / subdir / f"{stem}.cd",
            self.dir / "english" / subdir / f"{stem.upper()}.CD",
            self.dir / subdir / f"{stem}.cd",
            self.dir / f"{stem}.cd",
            self.dir / f"{stem}.txt",
            self.dir / f"{stem.upper()}.CD",
        ]
        for p in candidates:
            if p.exists():
                return p
        return None

    def _load_phonology(self) -> None:
        p = self._find_file("epw", "epw")
        if not p:
            return
        with open(p, encoding="utf-8", errors="replace") as f:
            for line in f:
                cols = line.rstrip("\r\n").split("\\")
                if len(cols) < 7:
                    continue
                word = cols[1].strip().lower()
                if not word or " " in word:
                    continue
                # Iterate over all pronunciation groups: (PronStatus, PhonStrsDISC, PhonCVBr, PhonSylBCLX)
                idx = 5
                while idx + 1 < len(cols):
                    disc = cols[idx + 1] if idx + 1 < len(cols) else ""
                    bclx = cols[idx + 3] if idx + 3 < len(cols) else ""
                    digits = _parse_disc_stress(disc) or _parse_bclx_stress(bclx)
                    if digits:
                        bucket = self.stress.setdefault(word, [])
                        if digits not in bucket:
                            bucket.append(digits)
                    idx += 4

    def _load_morphology(self) -> None:
        p = self._find_file("eml", "eml")
        if not p:
            return
        with open(p, encoding="utf-8", errors="replace") as f:
            for line in f:
                cols = line.rstrip("\r\n").split("\\")
                if len(cols) < 5:
                    continue
                word = cols[1].strip().lower()
                if not word or " " in word:
                    continue
                # Extract immediate morphological segmentation fields (contain '+' morphemes, no brackets/spaces)
                for col in cols[4:]:
                    seg = col.strip().lower()
                    if "+" in seg and "[" not in seg and "(" not in seg and " " not in seg:
                        parts = [x.strip() for x in seg.split("+") if x.strip() and x.strip() != word]
                        if parts:
                            bucket = self.analyses.setdefault(word, [])
                            if parts not in bucket:
                                bucket.append(parts)

    @classmethod
    def open_if_exists(cls, celex_dir: Path) -> Optional["CelexIndex"]:
        d = Path(celex_dir)
        if not d.is_dir():
            return None
        try:
            inst = cls(d)
            return inst if (inst.stress or inst.analyses) else None
        except Exception:  # noqa: BLE001
            return None

    def pron_digits(self, word: str) -> Optional[List[int]]:
        variants = self.stress.get(word.strip().lower())
        return list(variants[0]) if variants else None

    def pron_digits_all(self, word: str) -> List[List[int]]:
        return [list(v) for v in self.stress.get(word.strip().lower(), [])]

    def bases_of(self, word: str) -> List[str]:
        """Return candidate stem morphemes from the default (first) and alternative analyses."""
        analyses = self.analyses.get(word.strip().lower(), [])
        out: List[str] = []
        for parts in analyses:
            for part in parts:
                if part not in out:
                    out.append(part)
        return out

    def analyses_of(self, word: str) -> List[List[str]]:
        return [list(a) for a in self.analyses.get(word.strip().lower(), [])]

"""Optional loader for LDC CELEX2 English files (epw.cd, eml.cd) if placed in data/celex/."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional


class CelexIndex:
    """Reads CELEX2 English phonology (epw.cd) and morphology (eml.cd) when locally installed."""

    def __init__(self, celex_dir: Path):
        self.dir = Path(celex_dir)
        self.stress: Dict[str, List[int]] = {}
        self.parents: Dict[str, List[str]] = {}
        self._load_phonology()
        self._load_morphology()

    def _find_file(self, stem: str) -> Optional[Path]:
        for name in (f"{stem}.cd", f"{stem}.txt", stem.upper() + ".CD"):
            p = self.dir / name
            if p.exists():
                return p
        return None

    def _load_phonology(self) -> None:
        p = self._find_file("epw")
        if not p:
            return
        with open(p, encoding="utf-8", errors="replace") as f:
            for line in f:
                cols = line.rstrip("\r\n").split("\\")
                if len(cols) < 6:
                    continue
                word = cols[1].strip().lower()
                if not word or " " in word or word in self.stress:
                    continue
                # Field 5 in CELEX epw.cd uses [syllable] brackets with ' for primary and " for secondary
                struc = cols[5]
                syls = re.findall(r"\[[^\]]+\]", struc)
                if not syls:
                    continue
                digits = [1 if "'" in s else (2 if '"' in s else 0) for s in syls]
                if len(digits) == 1:
                    digits = [1]
                if 1 in digits:
                    self.stress[word] = digits

    def _load_morphology(self) -> None:
        p = self._find_file("eml")
        if not p:
            return
        with open(p, encoding="utf-8", errors="replace") as f:
            for line in f:
                cols = line.rstrip("\r\n").split("\\")
                if len(cols) < 11:
                    continue
                word = cols[1].strip().lower()
                imm = cols[10].strip().lower() if len(cols) > 10 else ""
                if word and imm and "+" in imm:
                    parts = [x.strip() for x in imm.split("+") if x.strip() and x.strip() != word]
                    if parts:
                        self.parents[word] = parts

    @classmethod
    def open_if_exists(cls, celex_dir: Path) -> Optional["CelexIndex"]:
        d = Path(celex_dir)
        if not d.is_dir():
            return None
        try:
            inst = cls(d)
            return inst if (inst.stress or inst.parents) else None
        except Exception:  # noqa: BLE001
            return None

    def pron_digits(self, word: str) -> Optional[List[int]]:
        return self.stress.get(word.strip().lower())

    def bases_of(self, word: str) -> List[str]:
        return list(self.parents.get(word.strip().lower(), []))

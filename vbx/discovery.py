"""Scan a lexicon for derived words and the relatives that could influence them."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .families import orthographic_relatives
from .lexicon import Lexicon


@dataclass
class Row:
    derivative: str
    base: str
    base_value: int
    derived_value: int
    n_new: int
    remote: List[Tuple[str, int]] = field(default_factory=list)  # (word, value)
    split: bool = False        # some remote relative disagrees with the local base
    outcome: str = ""          # local / remote / neither / uninformative
    ambiguous: bool = False    # base or derivative has pronunciations that disagree


def base_candidates(derivative: str, affix: str) -> List[str]:
    """Plausible bases of a derivative, by spelling. Order = preference."""
    if not derivative.endswith(affix):
        return []
    stem = derivative[: -len(affix)]
    if len(stem) < 3:
        return []
    out = [stem, stem + "e", stem + "ate"]
    if stem.endswith("i"):
        out.append(stem[:-1] + "y")
    return list(dict.fromkeys(out))


def exclude_target(base: str, relatives, affix: str):
    """Drop relatives that ARE the word being predicted (base + affix): they would give away the answer."""
    kept = [r for r in relatives if base not in base_candidates(r, affix)]
    dropped = [r for r in relatives if r not in kept]
    return kept, dropped


def scan_affix(lex: Lexicon, affix: str, feature: str, max_rows: int = 5000) -> List[Row]:
    affix = affix.lower().strip()
    if not affix:
        raise ValueError("Affix is empty.")
    rows: List[Row] = []
    for d in sorted(lex.entries):
        if not d.endswith(affix) or d == affix:
            continue
        base = next((b for b in base_candidates(d, affix) if b in lex and b != d), None)
        if base is None:
            continue
        bv, dv, n_new = lex.feature(base, feature), lex.feature(d, feature), lex.n_syl(d)
        if bv is None or dv is None or n_new is None:
            continue
        remote = []
        for r in orthographic_relatives(base, lex, limit=40):
            if r in (d, base):
                continue
            rv = lex.feature(r, feature)
            if rv is not None:
                remote.append((r, rv))
        split = any(v != bv for _, v in remote)
        if not split:
            outcome = "uninformative"
        elif dv == bv:
            outcome = "local"
        elif dv in {v for _, v in remote}:
            outcome = "remote"
        else:
            outcome = "neither"
        amb = len(lex.feature_set(base, feature)) > 1 or len(lex.feature_set(d, feature)) > 1
        rows.append(Row(d, base, bv, dv, n_new, remote, split, outcome, amb))
        if len(rows) >= max_rows:
            break
    return rows


def summarize(rows: List[Row], drop_ambiguous: bool = False) -> Dict[str, int]:
    out = {"pairs": len(rows), "split": 0, "local": 0, "remote": 0, "neither": 0,
           "ambiguous": sum(r.ambiguous for r in rows)}
    for r in rows:
        if drop_ambiguous and r.ambiguous:
            continue
        if r.split:
            out["split"] += 1
            out[r.outcome] += 1
    return out

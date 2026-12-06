"""Scan a lexicon for derived words and the relatives that could influence them."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

from . import families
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
    base_evidence: str = ""    # wiktionary-affix | wiktionary-text | spelling
    remote_src: Dict[str, str] = field(default_factory=dict)   # relative -> wiktionary | spelling


def base_candidates(derivative: str, affix: str) -> List[str]:
    """Spelling-based GUESSES at the base, in no particular order of truth.

    Candidates only. `choose_base` decides among them using evidence.
    """
    if not derivative.endswith(affix):
        return []
    stem = derivative[: -len(affix)]
    if len(stem) < 3:
        return []
    out = [stem, stem + "e", stem + "ate"]
    if stem.endswith("i"):
        out.append(stem[:-1] + "y")                 # remedi-al <- remedy
    if stem.endswith("at"):
        out.append(stem[:-2] + "e")                 # admirat-ion <- admire
    if stem.endswith("bil"):
        out.append(stem[:-3] + "ble")               # possibil-ity <- possible
    if len(stem) > 3 and stem[-1] == stem[-2]:
        out.append(stem[:-1])                       # stopp-ing <- stop
    return list(dict.fromkeys(out))


def spell_forms(base: str, affix: str) -> List[str]:
    """Ways the spelling of base + affix could look (the reverse of base_candidates)."""
    out = [base + affix]
    if base.endswith("e"):
        out.append(base[:-1] + affix)
    if base.endswith("y"):
        out.append(base[:-1] + "i" + affix)
    if base.endswith("ble"):
        out.append(base[:-3] + "bil" + affix)
    if base.endswith("ate"):
        out.append(base[:-3] + affix)
    return list(dict.fromkeys(out))


def find_derivative(base: str, affix: str, lex: Lexicon) -> Optional[str]:
    """The real word base + affix, if the dictionary has it."""
    return next((w for w in spell_forms(base, affix) if w in lex and w != base), None)


def decompose_word(word: str, lex: Lexicon, affixes, wikt=None, morphy=None, celex=None) -> Optional[Tuple[str, str]]:
    """Split a derived word into (base, affix) using dictionary/morphological evidence."""
    w = word.strip().lower()
    if not w:
        return None
    for aff in sorted(affixes, key=len, reverse=True):
        if w.endswith(aff) and len(w) > len(aff) + 2:
            chosen = choose_base(w, aff, lex, wikt=wikt, morphy=morphy, celex=celex)
            if chosen is not None:
                return chosen[0], aff
            if wikt is not None:
                for c in base_candidates(w, aff):
                    if c != w and wikt.lookup(c):
                        return c, aff
    if morphy is not None:
        for base, aff, kind in morphy.parents.get(w, []):
            if kind == "suffix" and aff and (base in lex or (wikt is not None and wikt.lookup(base))):
                return base, aff
    return None


def _distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def choose_base(derivative: str, affix: str, lex: Lexicon, wikt=None, morphy=None, celex=None) -> Optional[Tuple[str, str]]:
    """Pick the most likely base and say what the choice rests on.

    Evidence labels: wiktionary-affix, wiktionary-text, celex, morphynet, spelling.
    """
    cands = [c for c in base_candidates(derivative, affix) if c in lex and c != derivative]
    if not cands:
        return None
    if wikt is not None:
        try:
            from .wiktionary import parse_etymology
            parts, text = set(), ""
            for e in wikt.lookup(derivative):
                info = parse_etymology(e)
                parts |= {p["text"].strip("-").lower() for p in info["parts"] if p["text"]}
                text += " " + info["text"].lower()
            for c in cands:
                if c in parts:
                    return c, "wiktionary-affix"
            for c in cands:
                if re.search(rf"\b{re.escape(c)}\b", text):
                    return c, "wiktionary-text"
        except Exception:  # noqa: BLE001
            pass
    if celex is not None:
        cb = set(celex.bases_of(derivative))
        for c in cands:
            if c in cb:
                return c, "celex"
    if morphy is not None:
        mb = set(morphy.bases_of(derivative, affix))
        for c in cands:
            if c in mb:
                return c, "morphynet"
    stem = derivative[: -len(affix)]
    best = min(range(len(cands)), key=lambda i: (_distance(stem, cands[i]), i))
    return cands[best], "spelling"


def exclude_target(base: str, relatives, affix: str):
    """Drop relatives that ARE the word being predicted (base + affix): they would give away the answer."""
    forms = set(spell_forms(base, affix))
    kept = [r for r in relatives if r not in forms and base not in base_candidates(r, affix)]
    dropped = [r for r in relatives if r not in kept]
    return kept, dropped


def scan_affix(lex: Lexicon, affix: str, feature: str, max_rows: int = 5000, wikt=None, morphy=None, celex=None,
               progress: Optional[Callable[[float, str], None]] = None) -> List[Row]:
    affix = affix.lower().strip()
    if not affix:
        raise ValueError("Affix is empty.")
    rows: List[Row] = []
    words = sorted(lex.entries)
    total = max(1, len(words))
    step = max(250, total // 40)
    for idx, d in enumerate(words):
        if progress and idx % step == 0:
            progress(idx / total, f"Scanning -{affix} ({len(rows)} matches)")
        if not d.endswith(affix) or d == affix:
            continue
        chosen = choose_base(d, affix, lex, wikt, morphy=morphy, celex=celex)
        if chosen is None:
            continue
        base, evidence = chosen
        bv, dv, n_new = lex.feature(base, feature), lex.feature(d, feature), lex.n_syl(d)
        if bv is None or dv is None or n_new is None:
            continue
        fam = families.build_family(base, lex, wikt, limit=40, mode="both" if (wikt or morphy or celex) else "spelling",
                                    morphy=morphy, celex=celex)
        remote, src = [], {}
        for r in fam.relatives:
            if r in (d, base):
                continue
            rv = lex.feature(r, feature)
            if rv is not None:
                remote.append((r, rv))
                src[r] = fam.provenance.get(r, "spelling")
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
        rows.append(Row(d, base, bv, dv, n_new, remote, split, outcome, amb, evidence, src))
        if len(rows) >= max_rows:
            break
    if progress:
        progress(1.0, f"Scanned -{affix} ({len(rows)} matches)")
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


_INFLECTIONS = {"s", "es", "ed", "d", "ing"}


def estimate_added_syllables(affix: str) -> int:
    """Rough syllable count of an ending, from spelling. Editable in the app."""
    a = affix.lower().strip("-")
    n = len(re.findall(r"[aeiouy]+", a))
    if n > 1 and a.endswith("e") and not a.endswith("le"):
        n -= 1          # silent final e: -ive, -ize
    return n


def discover_endings(lex: Lexicon, min_count: int = 25, kmin: int = 2, kmax: int = 6, top: int = 60):
    """Endings that turn many dictionary words into other dictionary words.

    Returns [(ending, count, example_word, example_base)] sorted by count.
    """
    counts: Dict[str, int] = {}
    example: Dict[str, Tuple[str, str]] = {}
    for w in lex.entries:
        for k in range(kmin, min(kmax, len(w) - 3) + 1):
            e = w[-k:]
            if e in _INFLECTIONS or not e.isalpha():
                continue
            b = next((c for c in base_candidates(w, e) if c in lex and c != w), None)
            if b:
                counts[e] = counts.get(e, 0) + 1
                example.setdefault(e, (w, b))
    rows = [(e, c, *example[e]) for e, c in counts.items() if c >= min_count]
    rows.sort(key=lambda r: -r[1])
    return rows[:top]

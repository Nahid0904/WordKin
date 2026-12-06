"""How many syllables does base + ending have, and how does a word split into syllables?"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import List, Optional, Tuple

from .discovery import Row, estimate_added_syllables
from .lexicon import Lexicon

MIN_EXAMPLES = 5

_VALID_ONSETS = {
    "bl", "br", "ch", "cl", "cr", "dr", "dw", "fl", "fr", "gh", "gl", "gr",
    "kn", "ph", "pl", "pr", "qu", "sc", "sh", "sk", "sl", "sm", "sn", "sp",
    "sq", "st", "sw", "th", "tr", "tw", "wh", "wr",
}
_SILENT_DIGRAPHS = re.compile(r"(?:tion|sion|cious|tious)$")


def base_class(base: str) -> str:
    for suffix, name in (("ate", "ate"), ("e", "e"), ("y", "y")):
        if base.endswith(suffix):
            return name
    return "other"


@dataclass
class SyllableEstimate:
    added: int
    n_examples: int
    share: float
    how: str            # plain-language explanation shown to the user
    learned: bool       # True if learned from dictionary pairs, False if spelling heuristic


def estimate_added(rows: List[Row], lex: Lexicon, base: str, affix: str) -> SyllableEstimate:
    pairs = []
    for r in rows:
        nb = lex.n_syl(r.base)
        if nb is not None:
            pairs.append((base_class(r.base), r.n_new - nb))
    return _finish_estimate(pairs, base, affix)


def quick_estimate_added(lex: Lexicon, base: str, affix: str) -> SyllableEstimate:
    """Fast O(N) syllable estimate directly from lexicon pairs without building full families."""
    from .discovery import base_candidates
    a = affix.lower().strip()
    pairs: List[Tuple[str, int]] = []
    for d in lex.entries:
        if not d.endswith(a) or d == a:
            continue
        nd = lex.n_syl(d)
        if nd is None:
            continue
        for c in base_candidates(d, a):
            if c in lex and c != d:
                nb = lex.n_syl(c)
                if nb is not None:
                    pairs.append((base_class(c), nd - nb))
                break
        if len(pairs) >= 120:
            break
    return _finish_estimate(pairs, base, affix)


def _finish_estimate(pairs: List[Tuple[str, int]], base: str, affix: str) -> SyllableEstimate:
    cls = base_class(base)
    for label, pool in (
        (f"words ending in -{affix} built on bases ending in -{cls}" if cls != "other"
         else f"words ending in -{affix} built on other bases", [d for c, d in pairs if c == cls]),
        (f"all words ending in -{affix}", [d for _, d in pairs]),
    ):
        if len(pool) >= MIN_EXAMPLES:
            value, count = Counter(pool).most_common(1)[0]
            return SyllableEstimate(
                value, len(pool), count / len(pool),
                f"Learned from {len(pool)} dictionary {label}: {count / len(pool):.0%} add {value} syllable(s).",
                True,
            )
    h = estimate_added_syllables(affix)
    return SyllableEstimate(h, 0, 0.0, f"Too few dictionary examples of -{affix}; this is a spelling-based guess.", False)


def _find_nuclei(w: str) -> List[Tuple[int, int]]:
    """Find candidate orthographic vowel nuclei [(start, end), ...] in lowercase word w."""
    # Pre-split common vowel hiatus pairs (ia, io, eo, ua, uo, iu) except inside -tion/-sion/-cious/-tious
    raw = [(m.start(), m.end()) for m in re.finditer(r"[aeiouy]+", w)]
    if not raw:
        return []

    # Drop silent trailing -e (unless it's a single-vowel word or -Cle syllabic ending like -ble/-tle)
    if len(raw) > 1 and w.endswith("e") and raw[-1] == (len(w) - 1, len(w)):
        prev_char = w[-2]
        if not (prev_char == "l" and len(w) >= 3 and w[-3] not in "aeiouy"):
            raw.pop()

    # Expand hiatus vowel clusters (e.g. 'ia' in 'remediable' -> 'i' + 'a', 'eei' in 'coffeeize' -> 'ee' + 'i')
    nuclei: List[Tuple[int, int]] = []
    skip_hiatus_at = len(w) - 3 if _SILENT_DIGRAPHS.search(w) else -1
    for s, e in raw:
        seg = w[s:e]
        if len(seg) >= 2 and s < (skip_hiatus_at if skip_hiatus_at >= 0 else len(w)):
            split_done = False
            for pair in ("eei", "eea", "ooi", "ia", "io", "eo", "ua", "uo", "iu"):
                idx = seg.find(pair)
                if idx != -1:
                    mid = s + idx + (2 if len(pair) == 3 else 1)
                    nuclei.append((s, mid))
                    nuclei.append((mid, e))
                    split_done = True
                    break
            if split_done:
                continue
        nuclei.append((s, e))
    return nuclei


def syllabify_word(word: str, n_syllables: int) -> List[str]:
    """Split a word's spelling into `n_syllables` readable syllable chunks."""
    w = (word or "").strip()
    if n_syllables <= 1 or not w:
        return [w] if w else []
    low = w.lower()
    nuclei = _find_nuclei(low)
    if not nuclei:
        step = max(1, len(w) // n_syllables)
        out = [w[i * step:(i + 1) * step] for i in range(n_syllables - 1)]
        out.append(w[(n_syllables - 1) * step:])
        return [p for p in out if p]

    # Drop silent -ed / -es nuclei if we detected too many
    if len(nuclei) > n_syllables and (low.endswith("ed") or low.endswith("es")) and len(nuclei) > 1:
        nuclei.pop()

    # Merge closest nuclei if still too many
    while len(nuclei) > n_syllables and len(nuclei) > 1:
        # Prefer merging adjacent vowel clusters first
        idx = min(range(len(nuclei) - 1), key=lambda i: nuclei[i + 1][0] - nuclei[i][1])
        nuclei[idx : idx + 2] = [(nuclei[idx][0], nuclei[idx + 1][1])]

    # Split longest multi-letter nuclei if too few
    while len(nuclei) < n_syllables:
        idx = max(range(len(nuclei)), key=lambda i: nuclei[i][1] - nuclei[i][0])
        s, e = nuclei[idx]
        if e - s >= 2:
            mid = s + (e - s) // 2
            nuclei[idx : idx + 1] = [(s, mid), (mid, e)]
        else:
            break

    # If still fewer nuclei than requested syllables, split evenly by characters
    if len(nuclei) != n_syllables:
        n = min(n_syllables, len(w))
        cuts = [round(i * len(w) / n) for i in range(n + 1)]
        return [w[cuts[i]:cuts[i + 1]] for i in range(n)]

    # Place syllable boundaries across inter-nucleus consonant clusters
    cuts = [0]
    for i in range(len(nuclei) - 1):
        c_start = nuclei[i][1]
        c_end = nuclei[i + 1][0]
        cluster = low[c_start:c_end]
        k = len(cluster)
        if k == 0:
            cuts.append(c_start)
        elif k == 1:
            # Keep single consonant with following syllable unless it's a final syllabic -le preceded by double letter
            cuts.append(c_start)
        elif k == 2:
            if cluster[0] == cluster[1] or cluster not in _VALID_ONSETS:
                # Special case: -Cle at end of word (e.g. a-ble, ta-ble) unless double consonant (ap-ple)
                if i == len(nuclei) - 2 and cluster.endswith("l") and low.endswith("le") and cluster[0] != cluster[1]:
                    cuts.append(c_start)
                else:
                    cuts.append(c_start + 1)
            else:
                cuts.append(c_start)
        else:
            # 3+ consonants: keep valid 2-char onset on right if possible
            if cluster[-2:] in _VALID_ONSETS:
                cuts.append(c_end - 2)
            else:
                cuts.append(c_start + 1)
    cuts.append(len(w))
    return [w[cuts[i]:cuts[i + 1]] for i in range(len(cuts) - 1)]

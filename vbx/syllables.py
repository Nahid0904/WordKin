"""How many syllables does base + ending have? Learned from the dictionary, not guessed.

For an ending such as -able, the dictionary contains hundreds of real pairs (predict to
predictable, illustrate to illustrable...). We measure how many syllables each pair adds,
separately for bases ending in -e, -ate, -y and others, and use the most common answer.
Falls back to a spelling heuristic only when the dictionary has too few examples.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import List, Optional

from .discovery import Row, estimate_added_syllables
from .lexicon import Lexicon

MIN_EXAMPLES = 5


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
    cls = base_class(base)
    for label, pool in ((f"words ending in -{affix} built on bases ending in -{cls}" if cls != "other"
                         else f"words ending in -{affix} built on other bases", [d for c, d in pairs if c == cls]),
                        (f"all words ending in -{affix}", [d for _, d in pairs])):
        if len(pool) >= MIN_EXAMPLES:
            value, count = Counter(pool).most_common(1)[0]
            return SyllableEstimate(value, len(pool), count / len(pool),
                                    f"Learned from {len(pool)} dictionary {label}: {count / len(pool):.0%} add {value} syllable(s).",
                                    True)
    h = estimate_added_syllables(affix)
    return SyllableEstimate(h, 0, 0.0, f"Too few dictionary examples of -{affix}; this is a spelling-based guess.", False)

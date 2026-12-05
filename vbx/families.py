"""Find the relatives of a word (its "paradigm" or word family)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

from .lexicon import Lexicon

_SUFFIX_STRIP = re.compile(r"(ate|ize|ise|ify|e|y)$")
_INFLECTIONS = ("s", "es", "ed", "d", "ing")


def stem_root(word: str) -> str:
    """Crude spelling root: 'illustrate' -> 'illustr'. A guess; humans must review."""
    word = word.lower()
    root = _SUFFIX_STRIP.sub("", word)
    return root if len(root) >= 4 else word


def is_inflection(word: str, lex: Lexicon) -> bool:
    for suf in _INFLECTIONS:
        if word.endswith(suf) and len(word) > len(suf) + 2:
            stem = word[: -len(suf)]
            if stem in lex or stem + "e" in lex:
                return True
    return False


def orthographic_relatives(word: str, lex: Lexicon, limit: int = 60) -> List[str]:
    root = stem_root(word)
    found = [w for w in lex.with_prefix(root, limit=400)
             if w != word.lower() and not is_inflection(w, lex)]
    found.sort(key=lambda w: (len(w), w))
    return found[:limit]


@dataclass
class Family:
    word: str
    relatives: List[str] = field(default_factory=list)
    method: str = "spelling-based guess"
    notes: List[str] = field(default_factory=list)


def build_family(word: str, lex: Lexicon, wikt=None, limit: int = 60) -> Family:
    """Wiktionary relatives when available, else spelling-based guess."""
    word = word.strip().lower()
    fam = Family(word=word)
    if word not in lex:
        fam.notes.append(f"'{word}' is not in the pronunciation dictionary.")
        return fam
    wiki_rel: List[str] = []
    if wikt is not None:
        try:
            for e in wikt.lookup(word):
                wiki_rel += list(e.get("derived", [])) + list(e.get("related", []))
        except Exception as ex:  # noqa: BLE001
            fam.notes.append(f"Wiktionary lookup failed ({type(ex).__name__}); used spelling guess.")
    wiki_rel = [w.lower() for w in dict.fromkeys(wiki_rel) if isinstance(w, str)]
    wiki_rel = [w for w in wiki_rel if w in lex and w != word]
    if wiki_rel:
        fam.relatives = wiki_rel[:limit]
        fam.method = "Wiktionary derived/related terms"
    else:
        fam.relatives = orthographic_relatives(word, lex, limit)
        if wikt is not None:
            fam.notes.append("Wiktionary had no usable relatives for this word; used spelling guess.")
    if not fam.relatives:
        fam.notes.append("No relatives found.")
    return fam

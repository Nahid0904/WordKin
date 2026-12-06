"""Find the relatives of a word (its "paradigm" or word family)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from .lexicon import Lexicon

_SUFFIX_STRIP = re.compile(r"(ation|ition|able|ible|ment|ness|less|ity|ize|ise|ify|ate|ous|ive|al|ic|ly|e|y)$")
_PREFIX_STRIP = re.compile(r"^(anti|inter|super|trans|hyper|micro|under|over|non|pre|dis|mis|sub|un|re|in|im)")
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
    w = word.lower()
    root = stem_root(w)
    roots = [root]
    stripped = _PREFIX_STRIP.sub("", w)
    if stripped != w and len(stripped) >= 4:
        r2 = stem_root(stripped)
        if r2 not in roots and len(r2) >= 4:
            roots.append(r2)
    found: List[str] = []
    seen = {w}
    for rt in roots:
        for cand in lex.with_prefix(rt, limit=400):
            if cand not in seen and not is_inflection(cand, lex):
                seen.add(cand)
                found.append(cand)
    found.sort(key=lambda x: (len(x), x))
    return found[:limit]


@dataclass
class Family:
    word: str
    relatives: List[str] = field(default_factory=list)
    method: str = "spelling-based guess"
    notes: List[str] = field(default_factory=list)
    provenance: Dict[str, str] = field(default_factory=dict)   # relative -> "wiktionary" | "morphynet" | "celex" | "spelling"


def build_family(word: str, lex: Lexicon, wikt=None, limit: int = 60, mode: str = "auto",
                 known: Optional[Callable[[str], bool]] = None, morphy=None, celex=None) -> Family:
    """Find relatives. mode: auto | both | wiktionary | spelling.

    auto: Wiktionary/MorphyNet/CELEX lists when available, else a spelling-based guess.
    both: curated evidence relatives first, then spelling guesses (more recall, less precision).
    """
    word = word.strip().lower()
    fam = Family(word=word)
    known = known or (lambda w: w in lex)
    if not known(word):
        fam.notes.append(f"'{word}' is not in the pronunciation dictionary.")
        sug = lex.suggest(word)
        if sug:
            fam.notes.append("Did you mean: " + ", ".join(sug) + "?")
        return fam
    wiki_rel: List[str] = []
    if wikt is not None and mode != "spelling":
        try:
            for e in wikt.lookup(word):
                wiki_rel += list(e.get("derived", [])) + list(e.get("related", []))
        except Exception as ex:  # noqa: BLE001
            fam.notes.append(f"Wiktionary lookup failed ({type(ex).__name__}); used spelling guess.")
    wiki_rel = [w.lower() for w in dict.fromkeys(wiki_rel) if isinstance(w, str)]
    wiki_rel = [w for w in wiki_rel if known(w) and w != word]

    celex_rel: List[str] = []
    if celex is not None and mode != "spelling":
        celex_rel = [w for w in celex.bases_of(word) if known(w) and w != word]

    morphy_rel: List[str] = []
    if morphy is not None and mode != "spelling":
        morphy_rel = [w for w in morphy.relatives(word, limit=limit) if known(w) and w != word]

    curated = list(dict.fromkeys(wiki_rel + celex_rel + morphy_rel))
    spell = orthographic_relatives(word, lex, limit) if mode in ("auto", "both", "spelling") else []

    if mode == "wiktionary" or (mode in ("auto", "both") and curated):
        if mode == "both":
            fam.relatives = list(dict.fromkeys(curated + spell))[:limit]
            fam.method = "Wiktionary/MorphyNet lists plus spelling guesses" if morphy_rel else "Wiktionary lists plus spelling guesses"
        else:
            fam.relatives = curated[:limit]
            fam.method = "Wiktionary and MorphyNet derived/related terms" if morphy_rel else "Wiktionary derived and related terms"
    else:
        fam.relatives = spell
        if wikt is not None and mode == "auto":
            fam.notes.append("No curated relatives found for this word; used a spelling guess.")

    wset, cset, mset = set(wiki_rel), set(celex_rel), set(morphy_rel)
    fam.provenance = {
        r: ("wiktionary" if r in wset else ("celex" if r in cset else ("morphynet" if r in mset else "spelling")))
        for r in fam.relatives
    }
    if not fam.relatives:
        fam.notes.append("No relatives found in the dictionary; prediction uses the starting word and sound-pattern preference.")
    return fam

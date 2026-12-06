"""Optional extra meanings from WordNet (free, Princeton). pip install nltk, then
python -m nltk.downloader wordnet. Everything here fails quietly if WordNet is missing."""
from __future__ import annotations

import importlib.util
from typing import List, Optional

AVAILABLE = importlib.util.find_spec("nltk") is not None
_POS = {"n": "noun", "v": "verb", "a": "adjective", "s": "adjective", "r": "adverb"}


def wordnet_senses(word: str, limit: int = 6) -> Optional[List[dict]]:
    if not AVAILABLE:
        return None
    try:
        from nltk.corpus import wordnet as wn  # type: ignore
        syns = wn.synsets(word.lower())
    except Exception:  # noqa: BLE001  (missing corpus raises LookupError)
        return None
    out = []
    for sy in syns[:limit]:
        ex = (sy.examples() or [None])[0]
        syn = [l.name().replace("_", " ") for l in sy.lemmas() if l.name().lower() != word.lower()][:5]
        out.append({"pos": _POS.get(sy.pos(), sy.pos()), "gloss": sy.definition(), "example": ex, "synonyms": syn})
    return out or None

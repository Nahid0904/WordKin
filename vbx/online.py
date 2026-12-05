"""Optional online fallback: Free Dictionary API (api.dictionaryapi.dev).

Off by default. Any failure returns None; nothing here can crash the app.
Not an official Google or Oxford service. Coverage and 'origin' fields vary.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from functools import lru_cache
from typing import Optional


@lru_cache(maxsize=512)
def lookup_online(word: str, timeout: float = 6.0) -> Optional[dict]:
    word = word.strip().lower()
    if not word or not word.replace("-", "").replace("'", "").isalpha():
        return None
    url = "https://api.dictionaryapi.dev/api/v2/entries/en/" + urllib.parse.quote(word)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "vbx-research-prototype/0.1"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8", errors="replace"))
        if not isinstance(data, list) or not data:
            return None
        origins, defs = [], []
        for e in data:
            if isinstance(e, dict) and e.get("origin"):
                origins.append(e["origin"])
            for m in (e.get("meanings") or []) if isinstance(e, dict) else []:
                for d in (m.get("definitions") or [])[:2]:
                    if d.get("definition"):
                        defs.append(f"({m.get('partOfSpeech', '?')}) {d['definition']}")
        return {"origin": " ".join(dict.fromkeys(origins)) or None, "definitions": defs[:6]}
    except Exception:  # noqa: BLE001
        return None

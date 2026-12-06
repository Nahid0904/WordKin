"""Silent background lookup when internet is available; instant no-op offline.

Any network failure backs off briefly so offline usage stays instantaneous and silent.
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from functools import lru_cache
from typing import Dict, List, Optional

_OFFLINE_UNTIL = 0.0
_BACKOFF_S = 60.0
_TAG_RE = re.compile(r"<[^>]+>")


def _fetch_json(url: str, timeout: float = 2.0):
    global _OFFLINE_UNTIL
    if time.monotonic() < _OFFLINE_UNTIL:
        return None, False
    req = urllib.request.Request(url, headers={"User-Agent": "WordKin/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", errors="replace")), True
    except urllib.error.HTTPError as e:
        # 404 means reachable, just word not found
        return None, (e.code < 500)
    except Exception:  # noqa: BLE001
        _OFFLINE_UNTIL = time.monotonic() + _BACKOFF_S
        return None, False


def _from_dictionaryapi(word: str, timeout: float) -> tuple[Optional[dict], bool]:
    url = "https://api.dictionaryapi.dev/api/v2/entries/en/" + urllib.parse.quote(word)
    data, ok = _fetch_json(url, timeout=timeout)
    if not ok:
        return None, False
    if not isinstance(data, list) or not data:
        return None, True
    origins: List[str] = []
    defs: List[str] = []
    ipas: List[dict] = []
    seen_ipa = set()
    for e in data:
        if not isinstance(e, dict):
            continue
        if e.get("origin"):
            origins.append(str(e["origin"]))
        for ph in e.get("phonetics") or []:
            if isinstance(ph, dict) and isinstance(ph.get("text"), str) and ph["text"].strip():
                txt = ph["text"].strip()
                if txt not in seen_ipa:
                    seen_ipa.add(txt)
                    audio_url = (ph.get("audio") or "").lower()
                    tags = ["US"] if "-us." in audio_url else (["UK"] if "-uk." in audio_url else [])
                    ipas.append({"ipa": txt, "tags": tags})
        for m in e.get("meanings") or []:
            if not isinstance(m, dict):
                continue
            pos = m.get("partOfSpeech", "?")
            for d in (m.get("definitions") or [])[:2]:
                if isinstance(d, dict) and d.get("definition"):
                    defs.append(f"({pos}) {d['definition']}")
    return {
        "origin": " ".join(dict.fromkeys(origins)) or None,
        "definitions": defs[:6],
        "ipa": ipas[:4],
    }, True


def _from_wiktionary_rest(word: str, timeout: float) -> tuple[Optional[dict], bool]:
    url = "https://en.wiktionary.org/api/rest_v1/page/definition/" + urllib.parse.quote(word)
    data, ok = _fetch_json(url, timeout=timeout)
    if not ok or not isinstance(data, dict):
        return None, ok
    defs: List[str] = []
    for entry in data.get("en") or []:
        if not isinstance(entry, dict):
            continue
        pos = entry.get("partOfSpeech", "")
        for d in (entry.get("definitions") or [])[:2]:
            txt = _TAG_RE.sub("", d.get("definition") or "").strip() if isinstance(d, dict) else ""
            if txt:
                defs.append(f"({pos}) {txt}" if pos else txt)
    if not defs:
        return None, True
    return {"origin": None, "definitions": defs[:6], "ipa": []}, True


@lru_cache(maxsize=512)
def _cached_lookup(word: str, timeout: float) -> Optional[dict]:
    res, reachable = _from_dictionaryapi(word, timeout)
    if res and (res.get("definitions") or res.get("ipa") or res.get("origin")):
        return res
    if reachable:
        wres, _ = _from_wiktionary_rest(word, timeout)
        if wres:
            return wres
    return None


def lookup_online(word: str, timeout: float = 2.0) -> Optional[dict]:
    """Return dict with origin, definitions, ipa when reachable; else None silently."""
    w = word.strip().lower()
    if not w or not w.replace("-", "").replace("'", "").isalpha():
        return None
    if time.monotonic() < _OFFLINE_UNTIL:
        return None
    res = _cached_lookup(w, timeout)
    # If we hit a transient offline state during lookup, don't permanently cache None
    if res is None and time.monotonic() < _OFFLINE_UNTIL:
        _cached_lookup.cache_clear()
    return res

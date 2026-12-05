"""Wiktionary data via Kaikki/Wiktextract JSONL, stored in a local SQLite index.

Get the English file from https://kaikki.org (very large, several GB), then run
scripts/build_wikt_index.py once. Wiktionary text is CC BY-SA: credit it.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Callable, Dict, List, Optional

LANG_NAMES = {
    "en": "English", "enm": "Middle English", "ang": "Old English", "la": "Latin",
    "LL.": "Late Latin", "ML.": "Medieval Latin", "fr": "French", "fro": "Old French",
    "frm": "Middle French", "xno": "Anglo-Norman", "grc": "Ancient Greek", "el": "Greek",
    "de": "German", "goh": "Old High German", "nl": "Dutch", "non": "Old Norse",
    "es": "Spanish", "it": "Italian", "pt": "Portuguese", "ar": "Arabic", "hi": "Hindi",
    "sa": "Sanskrit", "fa": "Persian", "tr": "Turkish", "ru": "Russian", "ro": "Romanian",
    "ine-pro": "Proto-Indo-European", "gem-pro": "Proto-Germanic",
    "gmw-pro": "Proto-West Germanic", "itc-pro": "Proto-Italic", "cel-pro": "Proto-Celtic",
    "ja": "Japanese", "zh": "Chinese", "he": "Hebrew", "bn": "Bengali", "as": "Assamese",
}
_AFFIX_TEMPLATES = {"affix", "af", "suffix", "prefix", "confix", "compound", "com",
                    "surf", "surface analysis", "pre", "suf"}
_ORIGIN_TEMPLATES = {"inh", "inherited", "der", "derived", "bor", "borrowed", "lbor",
                     "slbor", "calque", "cal", "clq"}


def lang_name(code: Optional[str]) -> str:
    return LANG_NAMES.get(code or "", code or "unknown language")


def _clean(s) -> Optional[str]:
    return s.strip() if isinstance(s, str) and s.strip() else None


def _words(items) -> List[str]:
    out = []
    for it in items or []:
        w = it.get("word") if isinstance(it, dict) else it
        if isinstance(w, str) and w:
            out.append(w)
    return out


def build_index(jsonl_path: Path, db_path: Path, lang_code: str = "en",
                progress: Optional[Callable[[int], None]] = None) -> Dict[str, int]:
    """Stream the JSONL file into SQLite. Malformed lines are counted and skipped."""
    jsonl_path, db_path = Path(jsonl_path), Path(db_path)
    if not jsonl_path.exists():
        raise FileNotFoundError(f"{jsonl_path} not found")
    tmp = db_path.with_suffix(".tmp")
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(tmp)
    con.execute("""CREATE TABLE entries(key TEXT, word TEXT, pos TEXT, etymology TEXT,
                   templates TEXT, derived TEXT, related TEXT, gloss TEXT)""")
    stats = {"lines": 0, "kept": 0, "bad": 0}
    batch = []
    with open(jsonl_path, encoding="utf-8", errors="replace") as f:
        for line in f:
            stats["lines"] += 1
            try:
                o = json.loads(line)
                if o.get("lang_code") != lang_code or not isinstance(o.get("word"), str):
                    continue
                senses = o.get("senses") or []
                gloss = None
                for s in senses:
                    g = s.get("glosses") if isinstance(s, dict) else None
                    if g:
                        gloss = g[0]
                        break
                batch.append((o["word"].lower(), o["word"], o.get("pos"),
                              o.get("etymology_text"),
                              json.dumps(o.get("etymology_templates") or []),
                              json.dumps(_words(o.get("derived"))),
                              json.dumps(_words(o.get("related"))), gloss))
                stats["kept"] += 1
            except Exception:  # noqa: BLE001
                stats["bad"] += 1
                continue
            if len(batch) >= 5000:
                con.executemany("INSERT INTO entries VALUES (?,?,?,?,?,?,?,?)", batch)
                batch.clear()
                if progress:
                    progress(stats["lines"])
    if batch:
        con.executemany("INSERT INTO entries VALUES (?,?,?,?,?,?,?,?)", batch)
    con.execute("CREATE INDEX idx_key ON entries(key)")
    con.commit()
    con.close()
    tmp.replace(db_path)
    return stats


class WiktIndex:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.con = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True, check_same_thread=False)

    @classmethod
    def open_if_exists(cls, db_path: Path) -> Optional["WiktIndex"]:
        try:
            return cls(db_path) if Path(db_path).exists() else None
        except Exception:  # noqa: BLE001
            return None

    def lookup(self, word: str) -> List[dict]:
        rows = self.con.execute(
            "SELECT word,pos,etymology,templates,derived,related,gloss FROM entries WHERE key=?",
            (word.strip().lower(),)).fetchall()
        out = []
        for w, pos, ety, tpl, der, rel, gloss in rows:
            def load(s):
                try:
                    return json.loads(s) if s else []
                except Exception:  # noqa: BLE001
                    return []
            out.append({"word": w, "pos": pos, "etymology": ety, "templates": load(tpl),
                        "derived": load(der), "related": load(rel), "gloss": gloss})
        return out

    def first_gloss(self, word: str) -> Optional[str]:
        for e in self.lookup(word):
            if e["gloss"]:
                return e["gloss"]
        return None


def _args(t: dict) -> Dict[str, str]:
    a = t.get("args") or {}
    return {str(k): v for k, v in a.items() if isinstance(v, str)}


def parse_etymology(entry: dict) -> Dict[str, list]:
    """Pull structured parts and origin chain out of Wiktionary templates."""
    parts: List[dict] = []
    chain: List[dict] = []
    for t in entry.get("templates") or []:
        if not isinstance(t, dict):
            continue
        name, a = t.get("name"), _args(t)
        if name in _AFFIX_TEMPLATES and not parts:
            nums = sorted(int(k) for k in a if k.isdigit() and int(k) >= 2)
            texts = [_clean(a.get(str(n))) for n in nums]
            glosses = [_clean(a.get("t%d" % n)) or _clean(a.get("gloss%d" % n)) for n in nums]
            items = [(x, g) for x, g in zip(texts, glosses) if x]
            if name in ("suffix", "suf"):
                items = [(x if i == 0 else ("-" + x.lstrip("-")), g) for i, (x, g) in enumerate(items)]
            elif name in ("prefix", "pre"):
                last = len(items) - 1
                items = [(x if i == last else (x.rstrip("-") + "-"), g) for i, (x, g) in enumerate(items)]
            parts = [{"text": x, "gloss": g} for x, g in items]
        elif name in _ORIGIN_TEMPLATES:
            word = _clean(a.get("3")) or _clean(a.get("2"))
            code = _clean(a.get("2")) if _clean(a.get("3")) else _clean(a.get("1"))
            if word:
                chain.append({"relation": name, "lang": lang_name(code), "word": word,
                              "gloss": _clean(a.get("t")) or _clean(a.get("5"))})
    return {"parts": parts, "chain": chain, "text": entry.get("etymology") or ""}


def part_meaning(wikt: WiktIndex, part: str) -> Optional[str]:
    """Look up an affix or stem. Tries 'able', '-able', 'able-'."""
    p = part.strip()
    core = p.strip("-")
    for form in dict.fromkeys([p, core, "-" + core, core + "-"]):
        if not form:
            continue
        g = wikt.first_gloss(form)
        if g:
            return g
    return None

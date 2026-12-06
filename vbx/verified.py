"""Researcher review of word relationships, kept in a plain CSV you can open in Excel.

data/verified_relations.csv columns: base, relative, ending, status, note, reviewer
status: accepted | rejected | (absent = unreviewed). Rejected relatives are removed from
families; accepted ones are marked as verified.
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Dict, Iterable, Tuple

from . import config

PATH = config.DATA_DIR / "verified_relations.csv"
FIELDS = ["base", "relative", "ending", "status", "note", "reviewer"]
STATUSES = ("unreviewed", "accepted", "rejected")


def load(path: Path = PATH) -> Dict[Tuple[str, str], dict]:
    out: Dict[Tuple[str, str], dict] = {}
    try:
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("base") and r.get("relative"):
                    out[(r["base"].lower(), r["relative"].lower())] = r
    except FileNotFoundError:
        pass
    except Exception:  # noqa: BLE001
        return {}
    return out


def status_of(base: str, relative: str, store: Dict[Tuple[str, str], dict]) -> str:
    return (store.get((base.lower(), relative.lower())) or {}).get("status", "unreviewed")


def save(entries: Iterable[dict], path: Path = PATH) -> int:
    """Merge reviewed entries into the file. 'unreviewed' removes an entry. Returns rows written."""
    store = load(path)
    for e in entries:
        key = (e["base"].lower(), e["relative"].lower())
        if e.get("status", "unreviewed") == "unreviewed":
            store.pop(key, None)
        else:
            store[key] = {k: e.get(k, "") for k in FIELDS}
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in store.values():
            w.writerow({k: r.get(k, "") for k in FIELDS})
    return len(store)


def apply(base: str, relatives, store) -> Tuple[list, list]:
    """Remove rejected relatives. Returns (kept, rejected)."""
    kept = [r for r in relatives if status_of(base, r, store) != "rejected"]
    return kept, [r for r in relatives if r not in kept]

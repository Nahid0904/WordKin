"""Extensible MaxEnt / Lexical Conservatism pronunciation model.

Related forms ("bases") vote for the value of the tracked phonological feature
(for example, primary stress syllable). Faithfulness weights (w_local, w_remote,
and optional Zipf frequency scaling w_freq) compete against phonological markedness
constraints (graded right-edge lapse, Nonfinality, and pre-tonic left-edge lapse).
Scores pass through a softmax distribution over all candidate syllables.

Fitted constraint weights calibrated on the local CMU + Wiktionary + MorphyNet
corpus are stored in data/fitted_params.json and loaded via load_fitted_params().
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from . import config


@dataclass(frozen=True)
class Base:
    word: str
    value: Optional[int]          # value of the tracked feature in this relative
    kind: str                     # "local" or "remote"
    zipf: Optional[float] = None  # log10 frequency per billion words; None = unknown
    rel_type: str = "unspecified" # local | morphological | related-term | orthographic | verified | unspecified
    source: str = "unknown"       # local | wiktionary | morphynet | celex | verified | spelling | unknown

    def __post_init__(self) -> None:
        if self.value is not None and (not isinstance(self.value, int) or isinstance(self.value, bool)):
            raise TypeError(f"Base.value must be int or None (got {self.value!r})")
        if self.kind not in ("local", "remote"):
            raise ValueError(f"Base.kind must be 'local' or 'remote' (got {self.kind!r})")
        if self.zipf is not None and (not isinstance(self.zipf, (int, float)) or isinstance(self.zipf, bool)):
            raise TypeError(f"Base.zipf must be float/int or None (got {self.zipf!r})")
        if self.kind == "local":
            if self.rel_type == "unspecified":
                object.__setattr__(self, "rel_type", "local")
            if self.source == "unknown":
                object.__setattr__(self, "source", "local")


_REL_WEIGHT_FIELDS = ("w_wikt", "w_morphynet", "w_celex", "w_related", "w_verified", "w_spelling")


@dataclass
class Params:
    w_local: float = 1.0
    w_remote: float = 0.6
    w_mark: float = 1.0
    lapse: int = 3         # unstressed span threshold for lapse constraints
    w_freq: float = 0.0    # 0 = ignore frequency; >0 = frequent relatives vote louder
    w_nonfinal: float = 0.0    # Nonfinality penalty (avoid final stress in multisyllables)
    w_left_lapse: float = 0.0  # Pre-tonic lapse penalty (avoid stressing late syllables)
    w_need_penult: float = 0.0   # Pre-suffixal penultimate attraction (penalize != penult)
    w_avoid_penult: float = 0.0  # Penultimate extrametricality / *Penult (penalize == penult when n >= 3)
    w_heavy_penult: float = 0.0  # Weight-to-stress: penalize != penult when closed CC penult
    # Optional relationship/provenance weights (None -> inherit w_remote)
    w_wikt: Optional[float] = None
    w_morphynet: Optional[float] = None
    w_celex: Optional[float] = None
    w_related: Optional[float] = None
    w_verified: Optional[float] = None
    w_spelling: Optional[float] = None

    def validate(self) -> None:
        for name in (
            "w_local", "w_remote", "w_mark", "w_freq", "w_nonfinal", "w_left_lapse",
            "w_need_penult", "w_avoid_penult", "w_heavy_penult",
        ):
            v = getattr(self, name)
            if not isinstance(v, (int, float)) or math.isnan(v) or v < 0:
                raise ValueError(f"{name} must be a number >= 0 (got {v!r})")
        for name in _REL_WEIGHT_FIELDS:
            v = getattr(self, name)
            if v is not None and (not isinstance(v, (int, float)) or math.isnan(v) or v < 0):
                raise ValueError(f"{name} must be None or >= 0 (got {v!r})")
        if self.lapse < 1:
            raise ValueError("lapse must be at least 1")


def _right_lapse_violations(cand: int, n_new: int, lapse: int) -> float:
    return float(max(0, (n_new - cand) - (lapse - 1)))


def _left_lapse_violations(cand: int, n_new: int, lapse: int) -> float:
    return float(max(0, (cand - 1) - (lapse - 1)))


def _nonfinal_violation(cand: int, n_new: int) -> float:
    return 1.0 if (n_new >= 2 and cand == n_new) else 0.0


_DIGRAPHS = {"ch", "sh", "th", "ph", "gh", "wh", "qu", "ck", "ng"}


def has_heavy_penult(word: str, affix: str = "") -> bool:
    """Orthographic check whether the stem before affix closes with a non-digraph CC cluster."""
    w = (word or "").strip().lower()
    a = (affix or "").strip().lower()
    stem = w[: -len(a)] if (a and w.endswith(a) and len(w) > len(a)) else w
    if len(stem) < 3:
        return False
    m = re.search(r"[aeiouy]+([^aeiouy]+)$", stem)
    if not m:
        return False
    coda = m.group(1)
    return len(coda) >= 3 or (len(coda) == 2 and coda not in _DIGRAPHS)


Markedness = Callable[[int, int, Params], float]
MARKEDNESS: Dict[str, Markedness] = {
    "stress_from_left": lambda cand, n_new, p: _right_lapse_violations(cand, n_new, p.lapse),
    "stress_from_right": lambda cand, n_new, p: _left_lapse_violations(n_new - cand + 1, n_new, p.lapse),
}


def register_markedness(feature: str, fn: Markedness) -> None:
    MARKEDNESS[feature] = fn


def markedness(feature: str, cand: int, n_new: int, params: Params) -> float:
    fn = MARKEDNESS.get(feature)
    return float(fn(cand, n_new, params)) if fn else 0.0


def markedness_breakdown(
    feature: str, cand: int, n_new: int, params: Params, heavy_penult: bool = False,
) -> Dict[str, float]:
    """Total markedness penalty and per-constraint contributions."""
    right_v = markedness(feature, cand, n_new, params)
    right_pen = params.w_mark * right_v
    if feature == "stress_from_left":
        nonfin_v = _nonfinal_violation(cand, n_new)
        left_v = _left_lapse_violations(cand, n_new, params.lapse)
        need_pen_v = 1.0 if (n_new >= 2 and cand != n_new - 1) else 0.0
        avoid_pen_v = 1.0 if (n_new >= 3 and cand == n_new - 1) else 0.0
        heavy_pen_v = 1.0 if (heavy_penult and n_new >= 2 and cand != n_new - 1) else 0.0
    elif feature == "stress_from_right":
        nonfin_v = 1.0 if (n_new >= 2 and cand == 1) else 0.0
        left_v = _right_lapse_violations(n_new - cand + 1, n_new, params.lapse)
        need_pen_v = 1.0 if (n_new >= 2 and cand != 2) else 0.0
        avoid_pen_v = 1.0 if (n_new >= 3 and cand == 2) else 0.0
        heavy_pen_v = 1.0 if (heavy_penult and n_new >= 2 and cand != 2) else 0.0
    else:
        nonfin_v = left_v = need_pen_v = avoid_pen_v = heavy_pen_v = 0.0
    nonfin_pen = params.w_nonfinal * nonfin_v
    left_pen = params.w_left_lapse * left_v
    need_pen_pen = params.w_need_penult * need_pen_v
    avoid_pen_pen = params.w_avoid_penult * avoid_pen_v
    heavy_pen_pen = params.w_heavy_penult * heavy_pen_v
    total = right_pen + nonfin_pen + left_pen + need_pen_pen + avoid_pen_pen + heavy_pen_pen
    return {
        "total": total,
        "right_lapse": -right_pen,
        "nonfinality": -nonfin_pen,
        "left_lapse": -left_pen,
        "need_penult": -need_pen_pen,
        "avoid_penult": -avoid_pen_pen,
        "heavy_penult": -heavy_pen_pen,
    }


def vote_weight(b: Base, params: Params) -> float:
    if b.kind == "local":
        w = params.w_local
    else:
        src = (b.source or "unknown").lower()
        rel = (b.rel_type or "unspecified").lower()
        if (src == "verified" or rel == "verified") and params.w_verified is not None:
            w = params.w_verified
        elif (src == "spelling" or rel == "orthographic") and params.w_spelling is not None:
            w = params.w_spelling
        elif rel == "related-term" and params.w_related is not None:
            w = params.w_related
        elif src == "wiktionary" and params.w_wikt is not None:
            w = params.w_wikt
        elif src == "morphynet" and params.w_morphynet is not None:
            w = params.w_morphynet
        elif src == "celex" and params.w_celex is not None:
            w = params.w_celex
        else:
            w = params.w_remote
    if params.w_freq and b.zipf is not None:
        w *= max(0.0, 1.0 + params.w_freq * (b.zipf - 4.0) / 3.0)
    return w


def candidate_set(bases: Sequence[Base], n_new: int, feature: str) -> List[int]:
    """Every candidate the new word could have, independent of what the relatives vote for.

    For stress features that is every syllable 1..n_new, so a markedness-only account is
    not limited to positions the relatives happen to show. Other features use the values
    seen among the relatives.
    """
    if feature in ("stress_from_left", "stress_from_right"):
        return list(range(1, max(1, n_new) + 1))
    return sorted({b.value for b in bases if b.value is not None})


def prepare(bases: Sequence[Base], n_new: int, feature: str, params: Params):
    """Validate input; return (usable bases, candidates)."""
    params.validate()
    usable = [b for b in bases if b.value is not None]
    if not usable:
        raise ValueError("No related forms with a usable value. Pick a word that is in the dictionary.")
    if n_new < 1:
        raise ValueError("The new word must have at least 1 syllable.")
    return usable, candidate_set(usable, n_new, feature)


def softmax(scores: Dict[int, float]) -> Dict[int, float]:
    m = max(scores.values())
    exps = {c: math.exp(s - m) for c, s in scores.items()}
    z = sum(exps.values())
    return {c: e / z for c, e in exps.items()}


def argmax_candidate(scores: Dict[int, float]) -> int:
    """Highest score; ties go to the smaller candidate (deterministic)."""
    best, best_s = None, -math.inf
    for c in sorted(scores):
        if scores[c] > best_s + 1e-12:
            best, best_s = c, scores[c]
    return best


@dataclass
class Prediction:
    probs: Dict[int, float]
    scores: Dict[int, float]
    breakdown: Dict[int, dict]
    ignored: List[str] = field(default_factory=list)   # relatives whose value cannot occur in the new word

    @property
    def top(self) -> int:
        return argmax_candidate(self.scores)


def predict(bases: Sequence[Base], n_new: int, feature: str, params: Params,
            heavy_penult: bool = False) -> Prediction:
    usable, cands = prepare(bases, n_new, feature, params)
    scores: Dict[int, float] = {}
    breakdown: Dict[int, dict] = {}
    for c in cands:
        votes: Dict[str, float] = {}
        for b in usable:
            if b.value == c:
                votes[b.word] = votes.get(b.word, 0.0) + vote_weight(b, params)
        mb = markedness_breakdown(feature, c, n_new, params, heavy_penult=heavy_penult)
        pen = mb["total"]
        scores[c] = sum(votes.values()) - pen
        breakdown[c] = {
            "votes": votes,
            "markedness": -pen,
            "constraints": {k: v for k, v in mb.items() if k != "total"},
        }
    ignored = [b.word for b in usable if b.value not in cands]
    return Prediction(softmax(scores), scores, breakdown, ignored)


FITTED_PARAMS_PATH = config.DATA_DIR / "fitted_params.json"


def load_fitted_params(affix: Optional[str] = None,
                       path: Optional[Path] = None) -> Tuple[Params, Dict[str, object]]:
    """Load corpus-fitted constraint weights from fitted_params.json when present."""
    p = path or FITTED_PARAMS_PATH
    if not p.exists():
        return Params(), {"source": "default", "affix": None}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return Params(), {"source": "default", "affix": None}
    rec = None
    used_scope = "global"
    if affix and isinstance(data.get("by_affix"), dict) and affix in data["by_affix"]:
        rec = data["by_affix"][affix]
        used_scope = f"-{affix}"
    elif isinstance(data.get("global"), dict):
        rec = data["global"]
    if not isinstance(rec, dict):
        return Params(), {"source": "default", "affix": None}
    params = Params(
        w_local=float(rec.get("w_local", 1.0)),
        w_remote=float(rec.get("w_remote", 0.6)),
        w_mark=float(rec.get("w_mark", 1.0)),
        lapse=int(rec.get("lapse", 3)),
        w_freq=float(rec.get("w_freq", 0.0)),
        w_nonfinal=float(rec.get("w_nonfinal", 0.0)),
        w_left_lapse=float(rec.get("w_left_lapse", 0.0)),
        w_need_penult=float(rec.get("w_need_penult", 0.0)),
        w_avoid_penult=float(rec.get("w_avoid_penult", 0.0)),
        w_heavy_penult=float(rec.get("w_heavy_penult", 0.0)),
        w_wikt=(float(rec["w_wikt"]) if rec.get("w_wikt") is not None else None),
        w_morphynet=(float(rec["w_morphynet"]) if rec.get("w_morphynet") is not None else None),
        w_celex=(float(rec["w_celex"]) if rec.get("w_celex") is not None else None),
        w_related=(float(rec["w_related"]) if rec.get("w_related") is not None else None),
        w_verified=(float(rec["w_verified"]) if rec.get("w_verified") is not None else None),
        w_spelling=(float(rec["w_spelling"]) if rec.get("w_spelling") is not None else None),
    )
    meta = {
        "source": "corpus_fit",
        "scope": used_scope,
        "n_cases": rec.get("n"),
        "n_families": rec.get("n_families"),
        "cv_accuracy": rec.get("cv_accuracy"),
        "fit_accuracy": rec.get("fit_accuracy"),
        "global_fit_accuracy": rec.get("global_fit_accuracy"),
        "fit_procedure": rec.get("fit_procedure", "hierarchical" if used_scope == "global" else "single_affix"),
        "dataset": data.get("dataset", "CMU + Wiktionary + MorphyNet"),
    }
    return params, meta


def load_model_accuracies(path: Optional[Path] = None) -> Dict[str, object]:
    """Load pooled cross-validated model accuracies and dual-cohort benchmarks from fitted_params.json."""
    p = path or FITTED_PARAMS_PATH
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        g = data.get("global", {})
        if not isinstance(g, dict) or not g.get("all_models"):
            return {}
        return {
            "n": g.get("n"),
            "n_families": g.get("n_families"),
            "cv_accuracy": g.get("cv_accuracy"),
            "fit_accuracy": g.get("fit_accuracy"),
            "global_fit_accuracy": g.get("global_fit_accuracy"),
            "fit_procedure": g.get("fit_procedure", "hierarchical"),
            "dataset": data.get("dataset", "CMU + Wiktionary + MorphyNet"),
            "models": list(g.get("all_models", [])),
            "by_affix": dict(data.get("by_affix", {})),
            "benchmarks": dict(data.get("benchmarks", {})),
            "protocol": dict(data.get("protocol", {})),
        }
    except Exception:  # noqa: BLE001
        return {}

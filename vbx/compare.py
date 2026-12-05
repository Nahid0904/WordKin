"""Compare simplified stand-ins for rival accounts, with honest out-of-sample checks.

These are NOT the published models. They are:
  voting       : the local base and all remote relatives vote
  local_only   : only the local base votes (a single-base account)
  markedness   : only the markedness rule decides (no lexical influence)
plus a trivial baseline: "the new word copies its base".

Settings are fitted by a small pattern search on log-likelihood. Reported numbers
come from k-fold cross-validation (settings fitted on training folds only), with
bootstrap confidence intervals. Small samples give wide intervals: read them.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from .discovery import Row
from .model import Base, Params, predict

FLOOR = 1e-3   # probability floor when the model never offered the actual value
MODELS = {
    "voting": "Voting Bases (all relatives vote)",
    "local_only": "Local base only",
    "markedness": "Markedness only",
}
# which parameters each model is allowed to fit
FREE = {"voting": ["w_local", "w_remote", "w_mark"],
        "local_only": ["w_local", "w_mark"],
        "markedness": ["w_mark"]}


@dataclass
class Case:
    derivative: str
    actual: int
    bases: List[Base]
    n_new: int


def rows_to_cases(rows: List[Row], only_split: bool = True, drop_ambiguous: bool = True,
                  zipf_fn: Optional[Callable[[str], Optional[float]]] = None) -> List[Case]:
    cases = []
    for r in rows:
        if only_split and not r.split:
            continue
        if drop_ambiguous and r.ambiguous:
            continue
        z = zipf_fn or (lambda w: None)
        bases = [Base(r.base, r.base_value, "local", z(r.base))] + \
                [Base(w, v, "remote", z(w)) for w, v in r.remote]
        cases.append(Case(r.derivative, r.derived_value, bases, r.n_new))
    return cases


def evaluate(cases: Sequence[Case], feature: str, params: Params) -> Dict[str, object]:
    if not cases:
        return {"n": 0, "accuracy": float("nan"), "loglik": float("nan"), "hits": []}
    hits, ll = [], 0.0
    for c in cases:
        pred = predict(c.bases, c.n_new, feature, params)
        hits.append(int(pred.top == c.actual))
        ll += math.log(max(pred.probs.get(c.actual, 0.0), FLOOR))
    return {"n": len(cases), "accuracy": sum(hits) / len(hits), "loglik": ll, "hits": hits}


def _make_params(model: str, vec: Dict[str, float], base: Params) -> Params:
    p = Params(**{**base.__dict__})
    if model == "local_only":
        p.w_remote = 0.0
    elif model == "markedness":
        p.w_local = p.w_remote = 0.0
    for k, v in vec.items():
        setattr(p, k, v)
    return p


def fit(cases: Sequence[Case], feature: str, model: str, base: Optional[Params] = None,
        l2: float = 0.01, free_extra: Sequence[str] = ()) -> Dict[str, object]:
    """Pattern search (coordinate moves, shrinking step) from several starting points."""
    base = base or Params()
    names = list(FREE[model]) + [x for x in free_extra if x not in FREE[model]]
    if not cases:
        return {**{k: getattr(_make_params(model, {}, base), k) for k in names}, "loglik": float("nan")}

    def obj(vec):
        ev = evaluate(cases, feature, _make_params(model, vec, base))
        return -ev["loglik"] + l2 * sum(v * v for v in vec.values())

    starts = [{"w_local": 1.0, "w_remote": 0.6, "w_mark": 1.0, "w_freq": 0.0},
              {"w_local": 1.0, "w_remote": 0.0, "w_mark": 0.0, "w_freq": 0.0},
              {"w_local": 2.0, "w_remote": 1.0, "w_mark": 2.0, "w_freq": 0.5}]
    best_vec, best_val = None, math.inf
    for st in starts:
        vec = {k: st[k] for k in names}
        val, step = obj(vec), 0.5
        while step > 1e-3:
            improved = False
            for k in names:
                for d in (step, -step):
                    cand = dict(vec)
                    cand[k] = min(10.0, max(0.0, cand[k] + d))
                    v = obj(cand)
                    if v < val - 1e-9:
                        vec, val, improved = cand, v, True
            if not improved:
                step /= 2
        if val < best_val:
            best_vec, best_val = vec, val
    ev = evaluate(cases, feature, _make_params(model, best_vec, base))
    return {**best_vec, "n": ev["n"], "accuracy": ev["accuracy"], "loglik": ev["loglik"]}


def bootstrap_ci(hits: Sequence[int], n_boot: int = 2000, seed: int = 0) -> Tuple[float, float]:
    if len(hits) < 2:
        return (float("nan"), float("nan"))
    rng = random.Random(seed)
    n = len(hits)
    means = sorted(sum(hits[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    return means[int(0.025 * n_boot)], means[int(0.975 * n_boot) - 1]


def cross_validate(cases: Sequence[Case], feature: str, model: str, k: int = 5,
                   seed: int = 0, base: Optional[Params] = None,
                   free_extra: Sequence[str] = ()) -> Dict[str, object]:
    cases = list(cases)
    if len(cases) < 4:
        return {"n": len(cases), "cv_accuracy": float("nan"), "cv_loglik": float("nan"),
                "ci": (float("nan"), float("nan")), "hits": [], "note": "fewer than 4 cases"}
    k = max(2, min(k, len(cases) // 2))
    idx = list(range(len(cases)))
    random.Random(seed).shuffle(idx)
    folds = [idx[i::k] for i in range(k)]
    hits, ll = [], 0.0
    base = base or Params()
    for f in range(k):
        test = [cases[i] for i in folds[f]]
        train = [cases[i] for g in range(k) if g != f for i in folds[g]]
        fitted = fit(train, feature, model, base, free_extra=free_extra)
        p = _make_params(model, {n: fitted[n] for n in FREE[model] + list(free_extra) if n in fitted}, base)
        ev = evaluate(test, feature, p)
        hits += ev["hits"]
        ll += ev["loglik"]
    return {"n": len(cases), "cv_accuracy": sum(hits) / len(hits), "cv_loglik": ll,
            "ci": bootstrap_ci(hits, seed=seed), "hits": hits, "note": f"{k}-fold"}


def baseline_copy_base(rows_cases: Sequence[Case]) -> Dict[str, object]:
    hits = [int(c.actual == next(b.value for b in c.bases if b.kind == "local")) for c in rows_cases]
    return {"n": len(hits), "accuracy": (sum(hits) / len(hits)) if hits else float("nan"),
            "ci": bootstrap_ci(hits)}


def compare_all(cases: Sequence[Case], feature: str, k: int = 5, seed: int = 0,
                base: Optional[Params] = None, use_freq: bool = False) -> List[Dict[str, object]]:
    extra = ["w_freq"] if use_freq else []
    out = []
    for key, label in MODELS.items():
        full = fit(cases, feature, key, base, free_extra=extra)
        cv = cross_validate(cases, feature, key, k, seed, base, free_extra=extra)
        out.append({"model": label, "n": full.get("n", 0),
                    "fit_accuracy": full.get("accuracy"), "fit_loglik": full.get("loglik"),
                    "cv_accuracy": cv["cv_accuracy"], "cv_ci_low": cv["ci"][0], "cv_ci_high": cv["ci"][1],
                    "cv_loglik": cv["cv_loglik"], "w_local": full.get("w_local"),
                    "w_remote": full.get("w_remote"), "w_mark": full.get("w_mark"),
                    "w_freq": full.get("w_freq")})
    b = baseline_copy_base(cases)
    out.append({"model": "Baseline: copy the base", "n": b["n"], "fit_accuracy": b["accuracy"],
                "cv_accuracy": b["accuracy"], "cv_ci_low": b["ci"][0], "cv_ci_high": b["ci"][1]})
    return out

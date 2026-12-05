"""Who decides? Voting-power analysis of a word family.

The new word's winning value W is whatever the full vote picks. A coalition S of
relatives "wins" if, voting alone (plus markedness), it also picks W. Then:

  * Shapley value of a relative: its average marginal contribution over all
    orders in which relatives could join. Shares sum to 1 when the lexicon, not
    markedness alone, decides the outcome.
  * Banzhaf value: probability that the relative is the swing voter in a random
    coalition.
  * Leave-one-out: does the winner change if this relative is deleted?

Both indices come from voting theory (Shapley-Shubik, Banzhaf). Applying them to
phonological bases is this project's idea; check the literature before claiming it.
Exact for up to `exact_limit` relatives, otherwise sampled with a fixed seed.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence

from .model import (Base, Params, argmax_candidate, markedness, predict, prepare,
                    softmax, vote_weight)


@dataclass
class PivotResult:
    winner: int
    method: str
    markedness_decides: bool        # markedness alone already picks the winner
    rows: List[dict]                # one per relative, sorted by Shapley value


class _Game:
    def __init__(self, bases: Sequence[Base], n_new: int, feature: str, params: Params):
        self.bases, self.cands = prepare(bases, n_new, feature, params)
        self.n = len(self.bases)
        self.idx = {c: i for i, c in enumerate(self.cands)}
        self.pen = [-(params.w_mark * markedness(feature, c, n_new, params)) for c in self.cands]
        self.w = [vote_weight(b, params) for b in self.bases]
        self.v = [self.idx[b.value] if b.value in self.idx else -1 for b in self.bases]

    def winner_of_scores(self, scores: List[float], strict: bool = True) -> int:
        """Index of the top candidate. A tie at the top gives -1 (nobody wins) when
        strict, or the smaller candidate when not (matches model.predict)."""
        top = max(scores)
        tops = [i for i, s in enumerate(scores) if s >= top - 1e-12]
        if len(tops) > 1 and strict:
            return -1
        return tops[0]

    def scores_mask(self, mask: int) -> List[float]:
        sc = list(self.pen)
        for i in range(self.n):
            if mask >> i & 1 and self.v[i] >= 0:
                sc[self.v[i]] += self.w[i]
        return sc

    def winner_mask(self, mask: int) -> int:
        return self.winner_of_scores(self.scores_mask(mask))


def analyze(bases: Sequence[Base], n_new: int, feature: str, params: Params,
            exact_limit: int = 14, samples: int = 3000, seed: int = 0) -> PivotResult:
    g = _Game(bases, n_new, feature, params)
    n, full = g.n, (1 << g.n) - 1
    W = g.winner_of_scores(g.scores_mask(full), strict=False)
    mark_decides = g.winner_of_scores(list(g.pen)) == W

    shap = [0.0] * n
    banz = [0.0] * n
    if n <= exact_limit:
        method = f"exact ({2 ** n} coalitions)"
        win = [int(g.winner_mask(m) == W) for m in range(full + 1)]
        fact = [math.factorial(k) for k in range(n + 1)]
        for i in range(n):
            bit, s_sum, b_sum = 1 << i, 0.0, 0.0
            for m in range(full + 1):
                if m & bit:
                    continue
                d = win[m | bit] - win[m]
                if d:
                    k = bin(m).count("1")
                    s_sum += d * fact[k] * fact[n - k - 1] / fact[n]
                    b_sum += d
            shap[i], banz[i] = s_sum, b_sum / (2 ** (n - 1))
    else:
        rng = random.Random(seed)
        method = f"sampled ({samples} random orders and coalitions, seed {seed})"
        perms = max(200, samples // 3)
        for _ in range(perms):
            order = list(range(n))
            rng.shuffle(order)
            sc, prev = list(g.pen), int(g.winner_of_scores(list(g.pen)) == W)
            for i in order:
                if g.v[i] >= 0:
                    sc[g.v[i]] += g.w[i]
                cur = int(g.winner_of_scores(sc) == W)
                shap[i] += (cur - prev) / perms
                prev = cur
        for _ in range(samples):
            mask = rng.getrandbits(n)
            base_win = int(g.winner_mask(mask) == W)
            for i in range(n):
                bit = 1 << i
                d = int(g.winner_mask(mask | bit) == W) - int(g.winner_mask(mask & ~bit) == W)
                banz[i] += d / samples

    full_probs = softmax({c: s for c, s in zip(g.cands, g.scores_mask(full))})
    rows = []
    for i, b in enumerate(g.bases):
        flips, dp = None, None
        if n >= 2:
            sc = g.scores_mask(full & ~(1 << i))
            flips = g.winner_of_scores(sc) != W
            p_wo = softmax({c: s for c, s in zip(g.cands, sc)})
            dp = full_probs[g.cands[W]] - p_wo[g.cands[W]]
        rows.append({"word": b.word, "kind": b.kind, "value": b.value, "weight": round(g.w[i], 4),
                     "shapley": shap[i], "banzhaf": banz[i],
                     "flips_if_removed": flips, "prob_drop_if_removed": dp})
    rows.sort(key=lambda r: -r["shapley"])
    return PivotResult(g.cands[W], method, mark_decides, rows)


def aggregate_influence(cases, feature: str, params: Params, exact_limit: int = 10,
                        samples: int = 600) -> Dict[str, float]:
    """Average share of decision power held by the local base versus all remote relatives."""
    loc = rem = 0.0
    used = mark_only = flipped_local = 0
    for c in cases:
        try:
            res = analyze(c.bases, c.n_new, feature, params, exact_limit, samples)
        except ValueError:
            continue
        if res.markedness_decides:
            mark_only += 1
            continue
        used += 1
        loc += sum(r["shapley"] for r in res.rows if r["kind"] == "local")
        rem += sum(r["shapley"] for r in res.rows if r["kind"] == "remote")
        flipped_local += int(any(r["kind"] == "local" and r["flips_if_removed"] for r in res.rows))
    if not used:
        return {"cases": 0, "markedness_only": mark_only, "local_share": float("nan"),
                "remote_share": float("nan"), "local_removal_flips": 0}
    return {"cases": used, "markedness_only": mark_only, "local_share": loc / used,
            "remote_share": rem / used, "local_removal_flips": flipped_local}

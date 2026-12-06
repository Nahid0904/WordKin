"""A simplified, extensible Voting Bases model (illustration, not the published fit).

Each related form (a "base") votes for the value of the tracked feature it has
(for example, primary stress on syllable 2). Local bases get weight w_local, remote
bases w_remote, optionally scaled by word frequency (w_freq). A markedness rule
subtracts from candidates the language dislikes. Scores go through a softmax.

Flexibility hooks:
  * new properties:  phonology.FEATURES[name] = fn
  * new markedness:  register_markedness(name, fn)   fn(candidate, n_new, params) -> violations
  * frequency:       Base.zipf (log-frequency) and Params.w_freq
Weights and the default markedness rule are placeholders. Replace them with the
group's own constraints and fitted values before drawing research conclusions.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple


@dataclass(frozen=True)
class Base:
    word: str
    value: int                    # value of the tracked feature in this relative
    kind: str                     # "local" or "remote"
    zipf: Optional[float] = None  # log10 frequency per billion words; None = unknown


@dataclass
class Params:
    w_local: float = 1.0
    w_remote: float = 0.6
    w_mark: float = 1.0
    lapse: int = 3       # stress followed by this many unstressed syllables = violation
    w_freq: float = 0.0  # 0 = ignore frequency; >0 = frequent relatives vote louder

    def validate(self) -> None:
        for name in ("w_local", "w_remote", "w_mark", "w_freq"):
            v = getattr(self, name)
            if not isinstance(v, (int, float)) or math.isnan(v) or v < 0:
                raise ValueError(f"{name} must be a number >= 0 (got {v!r})")
        if self.lapse < 1:
            raise ValueError("lapse must be at least 1")


Markedness = Callable[[int, int, Params], float]
MARKEDNESS: Dict[str, Markedness] = {
    "stress_from_left": lambda cand, n_new, p: 1.0 if (n_new - cand) >= p.lapse else 0.0,
    "stress_from_right": lambda cand, n_new, p: 1.0 if (cand - 1) >= p.lapse else 0.0,
}


def register_markedness(feature: str, fn: Markedness) -> None:
    MARKEDNESS[feature] = fn


def markedness(feature: str, cand: int, n_new: int, params: Params) -> float:
    fn = MARKEDNESS.get(feature)
    return float(fn(cand, n_new, params)) if fn else 0.0


def vote_weight(b: Base, params: Params) -> float:
    w = params.w_local if b.kind == "local" else params.w_remote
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


def predict(bases: Sequence[Base], n_new: int, feature: str, params: Params) -> Prediction:
    usable, cands = prepare(bases, n_new, feature, params)
    scores: Dict[int, float] = {}
    breakdown: Dict[int, dict] = {}
    for c in cands:
        votes: Dict[str, float] = {}
        for b in usable:
            if b.value == c:
                votes[b.word] = votes.get(b.word, 0.0) + vote_weight(b, params)
        pen = params.w_mark * markedness(feature, c, n_new, params)
        scores[c] = sum(votes.values()) - pen
        breakdown[c] = {"votes": votes, "markedness": -pen}
    ignored = [b.word for b in usable if b.value not in cands]
    return Prediction(softmax(scores), scores, breakdown, ignored)

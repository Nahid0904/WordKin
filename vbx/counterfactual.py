"""Case report: what each competing account predicts for ONE observed word.

For a derived word whose relatives disagree, this lines up the observed stress against
  - local-base account      (only the starting word votes)
  - pseudo-cyclic account   (all relatives vote)
  - markedness-only account (relatives ignored)
and reports the evidence ratio between the first two. It describes how well each simplified
account fits this word. It does not by itself prove a pseudo-cyclic analysis: that needs
verified relatives and the group's own constraints.
"""
from __future__ import annotations

import math
from typing import Dict

from .compare import FLOOR, MODELS, Case
from .model import Params, predict

LABEL = {"voting": "All relatives vote", "local_only": "Starting word only", "markedness": "Sound preference only"}


def case_report(case: Case, feature: str, fitted: Dict[str, Params]) -> dict:
    rows = []
    p_obs = {}
    for key in MODELS:
        if key not in fitted:
            continue
        pred = predict(case.bases, case.n_new, feature, fitted[key])
        p_obs[key] = max(pred.probs.get(case.actual, 0.0), FLOOR)
        rows.append({"theory": LABEL[key], "predicts": pred.top, "chance_of_top": pred.probs[pred.top],
                     "chance_of_observed": pred.probs.get(case.actual, 0.0), "correct": pred.top == case.actual})
    ratio = None
    if "voting" in p_obs and "local_only" in p_obs:
        ratio = p_obs["voting"] / p_obs["local_only"]
    local_val = next((b.value for b in case.bases if b.kind == "local"), None)
    remote_vals = sorted({b.value for b in case.bases if b.kind == "remote"} - {local_val})
    if ratio is None:
        text = "Not enough fitted theories to compare."
    elif ratio >= 3:
        text = (f"The observed stress (syllable {case.actual}) is {ratio:.1f} times more likely if all relatives "
                "vote than if only the starting word counts. This word favours remote influence.")
    elif ratio <= 1 / 3:
        text = (f"The observed stress (syllable {case.actual}) is {1 / ratio:.1f} times more likely if only the "
                "starting word counts. This word favours the local base.")
    else:
        text = "This word does not clearly favour either account."
    return {"observed": case.actual, "local_value": local_val, "remote_values": remote_vals,
            "ratio": ratio, "text": text, "rows": rows}

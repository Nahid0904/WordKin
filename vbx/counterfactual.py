"""Out-of-fold predictive case report & Counterfactual Lexical Family Explorer."""
from __future__ import annotations

from typing import Dict, List, Sequence

from .compare import FLOOR, MODELS, Case
from .model import Base, Params, predict, vote_weight
from . import pivot

LABEL = {"voting": "All relatives vote", "local_only": "Starting word only", "markedness": "Sound preference only"}


def case_report(case: Case, feature: str, fitted: Dict[str, Params]) -> dict:
    rows = []
    p_obs = {}
    for key in MODELS:
        if key not in fitted:
            continue
        pred = predict(case.bases, case.n_new, feature, fitted[key], heavy_penult=case.heavy_penult)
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
        text = (f"Predictive probability ratio: {ratio:.1f}x higher for Syllable {case.actual} under "
                "remote-relative voting than under local-base-only (descriptive comparison, not a Bayes factor).")
    elif ratio <= 1 / 3:
        text = (f"Predictive probability ratio: {1 / ratio:.1f}x higher for Syllable {case.actual} under "
                "local-base-only than under remote-relative voting (descriptive comparison, not a Bayes factor).")
    else:
        text = "This word does not clearly favour either account."
    return {"observed": case.actual, "local_value": local_val, "remote_values": remote_vals,
            "ratio": ratio, "text": text, "rows": rows}


def counterfactual_family_explorer(
    bases: Sequence[Base],
    n_new: int,
    feature: str,
    params: Params,
    *,
    heavy_penult: bool = False,
    excluded_words: Sequence[str] = (),
) -> dict:
    """Analyze competing explanations and simulate counterfactual removal of remote relationships."""
    excluded = {w.strip().lower() for w in excluded_words if w and w.strip()}
    base_pred = predict(bases, n_new, feature, params, heavy_penult=heavy_penult)

    # Active counterfactual subset (never drop the local base cleanly if no usable bases would remain)
    cf_bases = [b for b in bases if not (b.kind == "remote" and b.word.lower() in excluded)]
    if not any(b.value is not None for b in cf_bases):
        cf_bases = list(bases)
    cf_pred = predict(cf_bases, n_new, feature, params, heavy_penult=heavy_penult)

    # Shapley / pivot shares when tractable
    try:
        piv = pivot.analyze(bases, n_new, feature, params)
        shap_shares = dict(piv.get("shares") or {})
    except Exception:  # noqa: BLE001
        shap_shares = {}

    local_bases = [b for b in bases if b.kind == "local" and b.value is not None]
    remote_bases = [b for b in bases if b.kind == "remote" and b.value is not None]

    impacts: List[dict] = []
    for b in remote_bases:
        without = [x for x in bases if not (x.kind == "remote" and x.word == b.word)]
        if not any(x.value is not None for x in without):
            continue
        p_wo = predict(without, n_new, feature, params, heavy_penult=heavy_penult)
        delta_win = base_pred.probs.get(base_pred.top, 0.0) - p_wo.probs.get(base_pred.top, 0.0)
        tv_shift = 0.5 * sum(abs(base_pred.probs.get(c, 0.0) - p_wo.probs.get(c, 0.0)) for c in base_pred.probs)
        impacts.append({
            "word": b.word,
            "value": b.value,
            "rel_type": b.rel_type,
            "source": b.source,
            "weight": round(vote_weight(b, params), 4),
            "without_top": p_wo.top,
            "without_p_winner": p_wo.probs.get(base_pred.top, 0.0),
            "delta_p_winner": round(delta_win, 4),
            "tv_shift": round(tv_shift, 4),
            "flips": bool(p_wo.top != base_pred.top),
            "shapley_share": round(float(shap_shares.get(b.word, 0.0)), 4),
            "removed": b.word.lower() in excluded,
        })
    impacts.sort(key=lambda r: (-int(r["flips"]), -abs(r["tv_shift"]), r["word"]))

    # Group competing syllable explanations
    explanations: List[dict] = []
    for c in sorted(base_pred.probs):
        locs = [b for b in local_bases if b.value == c]
        rems = [b for b in remote_bases if b.value == c]
        if locs or rems or c in (base_pred.top, cf_pred.top):
            explanations.append({
                "syllable": c,
                "p_baseline": round(base_pred.probs.get(c, 0.0), 4),
                "p_counterfactual": round(cf_pred.probs.get(c, 0.0), 4),
                "local_words": [b.word for b in locs],
                "remote_words": [b.word for b in rems],
                "is_baseline_top": (c == base_pred.top),
                "is_cf_top": (c == cf_pred.top),
            })

    # Local-only vs all-remotes counterfactual summary
    local_only_bases = [b for b in bases if b.kind == "local"]
    lo_pred = predict(local_only_bases, n_new, feature, params, heavy_penult=heavy_penult) if local_only_bases else base_pred

    flippers = [it["word"] for it in impacts if it["flips"]]
    if excluded:
        delta_cf = cf_pred.probs.get(base_pred.top, 0.0) - base_pred.probs.get(base_pred.top, 0.0)
        if cf_pred.top != base_pred.top:
            summary = (
                f"Removing {', '.join(sorted(excluded))} flips the winning stress from Syllable {base_pred.top} "
                f"({base_pred.probs[base_pred.top]:.0%}) to Syllable {cf_pred.top} ({cf_pred.probs[cf_pred.top]:.0%})."
            )
        else:
            summary = (
                f"Removing {', '.join(sorted(excluded))} keeps Syllable {cf_pred.top} on top "
                f"(confidence changes from {base_pred.probs[base_pred.top]:.0%} to {cf_pred.probs[cf_pred.top]:.0%}, Δ={delta_cf:+.1%})."
            )
    elif flippers:
        summary = (
            f"{len(flippers)} remote relative(s) individually flip the outcome if removed ({', '.join(flippers[:4])}). "
            f"Local-base-only would predict Syllable {lo_pred.top} ({lo_pred.probs[lo_pred.top]:.0%})."
        )
    elif lo_pred.top != base_pred.top:
        summary = (
            f"Remote family evidence as a whole overturns the local base (Syllable {lo_pred.top} -> Syllable {base_pred.top}), "
            f"even though no single relative flips it alone."
        )
    else:
        summary = (
            f"Syllable {base_pred.top} remains stable under individual relationship ablations "
            f"(local-base-only predicts Syllable {lo_pred.top} at {lo_pred.probs[lo_pred.top]:.0%})."
        )

    return {
        "baseline_top": base_pred.top,
        "baseline_probs": dict(base_pred.probs),
        "cf_top": cf_pred.top,
        "cf_probs": dict(cf_pred.probs),
        "local_only_top": lo_pred.top,
        "local_only_probs": dict(lo_pred.probs),
        "excluded": sorted(excluded),
        "impacts": impacts,
        "local_bases": [{"word": b.word, "value": b.value, "rel_type": b.rel_type, "source": b.source,
                         "weight": round(vote_weight(b, params), 4)} for b in local_bases],
        "explanations": explanations,
        "summary": summary,
    }

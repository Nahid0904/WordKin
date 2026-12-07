"""Fit empirical constraint weights from local CMU + Wiktionary + MorphyNet data.

Usage:
    python scripts/fit_corpus_params.py
Outputs:
    data/fitted_params.json
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from vbx import celex as celex_mod, compare, config, discovery, lexicon, morphynet, wiktionary  # noqa: E402

OUT = config.DATA_DIR / "fitted_params.json"
FEATURE = "stress_from_left"


def _row_dict(res_rows, model_label: str) -> dict:
    for r in res_rows:
        if r.get("model") == model_label:
            return r
    return {}


def main() -> None:
    lex = lexicon.load_lexicon()
    wikt = wiktionary.WiktIndex.open_if_exists(config.WIKT_DB)
    morphy = morphynet.MorphyNet.open_if_exists(config.MORPHYNET_PATH)
    celex = celex_mod.CelexIndex.open_if_exists(config.CELEX_DIR)
    print(f"Lexicon: {len(lex):,} words ({lex.source}); wikt={bool(wikt)}; morphy={bool(morphy)}; celex={bool(celex)}", flush=True)

    by_affix = {}
    pooled_cases = []
    seen_derivs = set()

    for p in config.PATTERNS.values():
        aff = p.affix
        rows = discovery.scan_affix(lex, aff, FEATURE, wikt=wikt, morphy=morphy, celex=celex)
        # Prefer dictionary-backed base + at least one dictionary-backed relative
        cases = compare.rows_to_cases(rows, only_split=True, drop_ambiguous=True, concordance_only=True)
        filter_used = "dictionary_base_and_remote"
        if len(cases) < 12:
            cases = compare.rows_to_cases(rows, only_split=True, drop_ambiguous=True, concordance_only=False)
            filter_used = "all_disagreement_cases"
        if not cases:
            print(f"  -{aff}: 0 cases, skipping", flush=True)
            continue
        res = compare.compare_all(cases, FEATURE)
        vrow = _row_dict(res["rows"], compare.MODELS["voting"])
        by_affix[aff] = {
            "n": int(vrow.get("n", len(cases))),
            "n_families": int(res["n_families"]),
            "filter": filter_used,
            "w_local": round(float(vrow.get("w_local", 1.0)), 4),
            "w_remote": round(float(vrow.get("w_remote", 0.6)), 4),
            "w_mark": round(float(vrow.get("w_mark", 1.0)), 4),
            "w_nonfinal": round(float(vrow.get("w_nonfinal", 0.0)), 4),
            "w_left_lapse": round(float(vrow.get("w_left_lapse", 0.0)), 4),
            "w_freq": round(float(vrow.get("w_freq") or 0.0), 4),
            "lapse": 3,
            "cv_accuracy": round(float(vrow.get("cv_accuracy", 0.0)), 4) if vrow.get("cv_accuracy") == vrow.get("cv_accuracy") else None,
            "fit_accuracy": round(float(vrow.get("fit_accuracy", 0.0)), 4) if vrow.get("fit_accuracy") == vrow.get("fit_accuracy") else None,
        }
        print(
            f"  -{aff}: n={by_affix[aff]['n']} fam={by_affix[aff]['n_families']} ({filter_used}) "
            f"cv={by_affix[aff]['cv_accuracy']} fit={by_affix[aff]['fit_accuracy']} "
            f"w=({by_affix[aff]['w_local']}, {by_affix[aff]['w_remote']}, {by_affix[aff]['w_mark']}, "
            f"nf={by_affix[aff]['w_nonfinal']}, ll={by_affix[aff]['w_left_lapse']})",
            flush=True,
        )
        for c in cases:
            if c.derivative not in seen_derivs:
                seen_derivs.add(c.derivative)
                pooled_cases.append(c)

    if pooled_cases:
        gres = compare.compare_all(pooled_cases, FEATURE)
        gv = _row_dict(gres["rows"], compare.MODELS["voting"])
        global_rec = {
            "n": int(gv.get("n", len(pooled_cases))),
            "n_families": int(gres["n_families"]),
            "w_local": round(float(gv.get("w_local", 1.0)), 4),
            "w_remote": round(float(gv.get("w_remote", 0.6)), 4),
            "w_mark": round(float(gv.get("w_mark", 1.0)), 4),
            "w_nonfinal": round(float(gv.get("w_nonfinal", 0.0)), 4),
            "w_left_lapse": round(float(gv.get("w_left_lapse", 0.0)), 4),
            "w_freq": round(float(gv.get("w_freq") or 0.0), 4),
            "lapse": 3,
            "cv_accuracy": round(float(gv.get("cv_accuracy", 0.0)), 4),
            "fit_accuracy": round(float(gv.get("fit_accuracy", 0.0)), 4),
            "all_models": [
                {
                    "model": r["model"],
                    "n": r["n"],
                    "cv_accuracy": round(float(r["cv_accuracy"]), 4) if r.get("cv_accuracy") == r.get("cv_accuracy") else None,
                    "fit_accuracy": round(float(r["fit_accuracy"]), 4) if r.get("fit_accuracy") == r.get("fit_accuracy") else None,
                }
                for r in gres["rows"]
            ],
        }
    else:
        global_rec = {}

    payload = {
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "dataset": "+".join(
            [s for s in ("CMU", "Wiktionary" if wikt else "", "MorphyNet" if morphy else "", "CELEX2" if celex else "") if s]
        ),
        "global": global_rec,
        "by_affix": by_affix,
    }
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()

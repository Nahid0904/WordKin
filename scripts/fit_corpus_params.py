"""Fit empirical constraint weights from local CMU + Wiktionary + MorphyNet data.

Usage:
    python scripts/fit_corpus_params.py
Outputs:
    data/fitted_params.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from vbx import celex as celex_mod, compare, compose, config, discovery, lexicon, model, morphynet, wiktionary  # noqa: E402

OUT = config.DATA_DIR / "fitted_params.json"
FEATURE = "stress_from_left"


def _row_dict(res_rows, model_label: str) -> dict:
    for r in res_rows:
        if r.get("model") == model_label:
            return r
    return {}


def fit_prefixes_and_compounds(lex, wikt) -> tuple[dict, dict]:
    """Measure real CMUdict prefix stress rates and fit compound weights on closed noun compounds."""
    prefixes_out = {}
    target_prefixes = (
        "un", "re", "dis", "mis", "non", "pre", "over", "under", "super", "anti",
        "sub", "inter", "out", "de", "in", "im", "pro", "co", "micro", "hyper",
    )
    for pre in target_prefixes:
        n_tot = n_stem = n_pre = 0
        np_syl = compose.part_syllables(pre, is_prefix=True)
        for w in lex.entries:
            if w.startswith(pre) and len(w) > len(pre) + 2:
                stem = w[len(pre):]
                if stem in lex:
                    dw = lex.feature(w, FEATURE)
                    db = lex.feature(stem, FEATURE)
                    if dw and db:
                        n_tot += 1
                        if dw <= np_syl:
                            n_pre += 1
                        if dw == np_syl + db:
                            n_stem += 1
        if n_tot:
            prefixes_out[pre] = {
                "n": n_tot,
                "stem_rate": round(n_stem / n_tot, 4),
                "prefix_rate": round(n_pre / n_tot, 4),
            }
    print(f"Measured {len(prefixes_out)} prefixes from CMUdict.", flush=True)

    # Scan solid closed compounds (w1 + w2 in CMUdict, len >= 3 each)
    comp_cases = []
    n_left_wins = 0
    for w in sorted(w for w in lex.entries if len(w) >= 6):
        for i in range(3, len(w) - 2):
            w1, w2 = w[:i], w[i:]
            if w1 in lex and w2 in lex:
                n1 = lex.n_syl(w1)
                n_new = lex.n_syl(w)
                dw = lex.feature(w, FEATURE)
                d1 = lex.feature(w1, FEATURE)
                d2 = lex.feature(w2, FEATURE)
                if n1 and n_new and dw and d1 and d2 and dw in (d1, n1 + d2) and d1 != n1 + d2:
                    if wikt:
                        p1 = compose.primary_pos(w1, wikt)
                        p2 = compose.primary_pos(w2, wikt)
                        if p1 != "noun" or p2 != "noun":
                            break
                    bases = [
                        model.Base(w1, d1, "local"),
                        model.Base(w2, n1 + d2, "remote"),
                    ]
                    comp_cases.append(compare.Case(w, dw, bases, n_new, f"{w1}+{w2}"))
                    if dw == d1:
                        n_left_wins += 1
                break
        if len(comp_cases) >= 400:
            break

    comp_rec = {}
    if comp_cases:
        cres = compare.compare_all(comp_cases, FEATURE)
        cv_row = _row_dict(cres["rows"], compare.MODELS["voting"])
        comp_rec = {
            "n": int(cv_row.get("n", len(comp_cases))),
            "n_families": int(cres["n_families"]),
            "left_stress_rate": round(n_left_wins / len(comp_cases), 4),
            "w_local": round(float(cv_row.get("w_local", 1.8)), 4),
            "w_remote": round(float(cv_row.get("w_remote", 0.35)), 4),
            "w_mark": round(float(cv_row.get("w_mark", 0.5)), 4),
            "w_nonfinal": round(float(cv_row.get("w_nonfinal", 0.0)), 4),
            "w_left_lapse": round(float(cv_row.get("w_left_lapse", 0.0)), 4),
            "cv_accuracy": round(float(cv_row.get("cv_accuracy", 0.0)), 4),
            "fit_accuracy": round(float(cv_row.get("fit_accuracy", 0.0)), 4),
        }
        print(
            f"Compound fit: n={comp_rec['n']} left_rate={comp_rec['left_stress_rate']} "
            f"cv={comp_rec['cv_accuracy']} w=({comp_rec['w_local']}, {comp_rec['w_remote']}, {comp_rec['w_mark']})",
            flush=True,
        )
    return prefixes_out, comp_rec


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--update-compose", action="store_true", help="Only update prefix stats & compound fit in existing JSON")
    args = ap.parse_args()

    lex = lexicon.load_lexicon()
    wikt = wiktionary.WiktIndex.open_if_exists(config.WIKT_DB)
    morphy = morphynet.MorphyNet.open_if_exists(config.MORPHYNET_PATH)
    celex = celex_mod.CelexIndex.open_if_exists(config.CELEX_DIR)
    print(f"Lexicon: {len(lex):,} words ({lex.source}); wikt={bool(wikt)}; morphy={bool(morphy)}; celex={bool(celex)}", flush=True)

    prefixes_out, comp_rec = fit_prefixes_and_compounds(lex, wikt)
    if args.update_compose and OUT.exists():
        payload = json.loads(OUT.read_text(encoding="utf-8"))
        payload["generated_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        payload["prefixes"] = prefixes_out
        payload["compound"] = comp_rec
        OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"Updated {OUT} with prefixes + compound calibration", flush=True)
        return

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
            "w_need_penult": round(float(vrow.get("w_need_penult", 0.0)), 4),
            "w_avoid_penult": round(float(vrow.get("w_avoid_penult", 0.0)), 4),
            "w_heavy_penult": round(float(vrow.get("w_heavy_penult", 0.0)), 4),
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
        import random
        pooled_cases = compare.merge_cross_suffix_families(pooled_cases)
        gres = compare.compare_all(pooled_cases, FEATURE)
        gv = _row_dict(gres["rows"], compare.MODELS["voting"])
        poof = gres.get("oof_by_case", {})
        sel_hits = []
        for c in pooled_cases:
            vp = poof.get(c.derivative, {}).get("voting")
            if vp is not None:
                pr = model.predict(c.bases, c.n_new, FEATURE, vp, heavy_penult=c.heavy_penult)
                if pr.probs[pr.top] >= 0.60:
                    sel_hits.append(int(pr.top == c.actual))

        # Frozen 80/20 untouched family holdout verification
        all_fams = sorted({c.group for c in pooled_cases})
        random.Random(42).shuffle(all_fams)
        hold_fams = set(all_fams[: max(1, len(all_fams) // 5)])
        dev_c = [c for c in pooled_cases if c.group not in hold_fams]
        hold_c = [c for c in pooled_cases if c.group in hold_fams]
        g_dev, per_aff_dev = compare.fit_hierarchical(dev_c, FEATURE, "voting")
        g_dev_p = compare.make_params("voting", {n: g_dev[n] for n in compare.FREE["voting"] if n in g_dev}, model.Params())
        hold_hits, hold_sel = [], []
        for c in hold_c:
            p_use = per_aff_dev.get(c.affix, g_dev_p)
            pr = model.predict(c.bases, c.n_new, FEATURE, p_use, heavy_penult=c.heavy_penult)
            h = int(pr.top == c.actual)
            hold_hits.append(h)
            if pr.probs[pr.top] >= 0.60:
                hold_sel.append(h)

        global_rec = {
            "n": int(gv.get("n", len(pooled_cases))),
            "n_families": int(gres["n_families"]),
            "w_local": round(float(gv.get("w_local", 1.0)), 4),
            "w_remote": round(float(gv.get("w_remote", 0.6)), 4),
            "w_mark": round(float(gv.get("w_mark", 1.0)), 4),
            "w_nonfinal": round(float(gv.get("w_nonfinal", 0.0)), 4),
            "w_left_lapse": round(float(gv.get("w_left_lapse", 0.0)), 4),
            "w_need_penult": round(float(gv.get("w_need_penult", 0.0)), 4),
            "w_avoid_penult": round(float(gv.get("w_avoid_penult", 0.0)), 4),
            "w_heavy_penult": round(float(gv.get("w_heavy_penult", 0.0)), 4),
            "w_freq": round(float(gv.get("w_freq") or 0.0), 4),
            "lapse": 3,
            "cv_accuracy": round(float(gv.get("cv_accuracy", 0.0)), 4),
            "fit_accuracy": round(float(gv.get("fit_accuracy", 0.0)), 4),
            "selective_60_cov": round(len(sel_hits) / len(pooled_cases), 4) if pooled_cases else None,
            "selective_60_acc": round(sum(sel_hits) / len(sel_hits), 4) if sel_hits else None,
            "frozen_holdout": {
                "n": len(hold_c),
                "accuracy": round(sum(hold_hits) / len(hold_hits), 4) if hold_hits else None,
                "selective_60_cov": round(len(hold_sel) / len(hold_c), 4) if hold_c else None,
                "selective_60_acc": round(sum(hold_sel) / len(hold_sel), 4) if hold_sel else None,
            },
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
        print(
            f"POOLED HIERARCHICAL CV: n={global_rec['n']} fam={global_rec['n_families']} "
            f"cv={global_rec['cv_accuracy']} | sel>=0.60: cov={global_rec['selective_60_cov']} acc={global_rec['selective_60_acc']} | "
            f"frozen_holdout(n={global_rec['frozen_holdout']['n']}): {global_rec['frozen_holdout']['accuracy']} "
            f"(sel60={global_rec['frozen_holdout']['selective_60_acc']} @ cov={global_rec['frozen_holdout']['selective_60_cov']})",
            flush=True,
        )
    else:
        global_rec = {}

    payload = {
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "dataset": "+".join(
            [s for s in ("CMU", "Wiktionary" if wikt else "", "MorphyNet" if morphy else "", "CELEX2" if celex else "") if s]
        ),
        "global": global_rec,
        "by_affix": by_affix,
        "prefixes": prefixes_out,
        "compound": comp_rec,
    }
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()

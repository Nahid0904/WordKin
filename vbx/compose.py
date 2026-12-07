"""Multi-part word composition: Prefix + Base + Suffix and two-word Compounds / Phrases."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from . import config, discovery, families, model, pronounce, syllables

KNOWN_PREFIX_SYLLABLES: Dict[str, int] = {
    "a": 1, "bi": 1, "co": 1, "de": 1, "dis": 1, "em": 1, "en": 1, "ex": 1,
    "il": 1, "im": 1, "in": 1, "ir": 1, "mis": 1, "non": 1, "post": 1, "pre": 1,
    "pro": 1, "re": 1, "sub": 1, "trans": 1, "tri": 1, "un": 1,
    "ante": 2, "anti": 2, "auto": 2, "counter": 2, "extra": 2, "hyper": 2,
    "inter": 2, "intra": 2, "intro": 2, "macro": 2, "mega": 2, "meta": 2,
    "micro": 2, "mini": 2, "multi": 2, "omni": 2, "out": 1, "over": 2,
    "para": 2, "poly": 2, "semi": 2, "super": 2, "ultra": 2, "under": 2,
}

# Prefixes that behave like stressed left constituents primarily on nouns, vs stem-preserving on adj/verbs
DUAL_STRESS_PREFIXES = {"over", "under", "out", "super", "sub", "counter", "inter", "anti", "pre", "non"}


def clean_part(raw: Optional[str]) -> Optional[str]:
    """Normalize an optional prefix/suffix/word part; '' is allowed and means omitted."""
    s = (raw or "").strip().lower().strip("-").strip()
    if not s:
        return ""
    if not s.isalpha() or len(s) > 18:
        return None
    return s


def part_syllables(part: str, pron=None, is_prefix: bool = False) -> int:
    """Count syllables of a prefix or component word reliably."""
    p = (part or "").strip().lower()
    if not p:
        return 0
    if is_prefix and p in KNOWN_PREFIX_SYLLABLES:
        return KNOWN_PREFIX_SYLLABLES[p]
    if pron is not None:
        pr = pron.get(p)
        if pr and pr.reliable:
            return len(pr.digits)
    return max(1, pronounce._ortho_syllables(p))


def split_prefixed_syllables(prefix: str, stem_plus_suffix: str, n_new: int, pron=None) -> List[str]:
    """Syllabify prefix + stem cleanly without merging across the prefix boundary."""
    p = (prefix or "").strip().lower()
    if not p:
        return syllables.syllabify_word(stem_plus_suffix, n_new)
    n_pre = min(max(1, part_syllables(p, pron=pron, is_prefix=True)), max(1, n_new - 1))
    n_rem = max(1, n_new - n_pre)
    return syllables.syllabify_word(p, n_pre) + syllables.syllabify_word(stem_plus_suffix, n_rem)


def primary_pos(word: str, wikt=None) -> Optional[str]:
    """Return dominant Wiktionary POS for a word weighted by sense count."""
    if not wikt or not word:
        return None
    try:
        entries = wikt.lookup(word)
    except Exception:  # noqa: BLE001
        return None
    if not entries:
        return None
    scores: Dict[str, int] = {}
    for e in entries:
        pos = (e.get("pos") or "").lower().strip()
        if not pos:
            continue
        scores[pos] = scores.get(pos, 0) + max(1, len(e.get("senses") or []))
    return max(scores, key=scores.get) if scores else None


def combine_affixed_surface(
    prefix: str, base: str, suffix: str, lex, pron
) -> Tuple[str, str, Optional[str], Optional[pronounce.Pron]]:
    """Return (full_surface, stem_plus_suffix, actual_dict_word, actual_pron)."""
    pre = (prefix or "").strip().lower()
    b = (base or "").strip().lower()
    suf = (suffix or "").strip().lower()

    stem_cands: List[str] = []
    if suf:
        d = discovery.find_derivative(b, suf, lex)
        if d:
            stem_cands.append(d)
        for sf in discovery.spell_forms(b, suf):
            if sf not in stem_cands:
                stem_cands.append(sf)
    else:
        stem_cands.append(b)

    actual: Optional[str] = None
    actual_pron: Optional[pronounce.Pron] = None
    best_stem = stem_cands[0]
    for st_cand in stem_cands:
        full_cand = f"{pre}{st_cand}"
        cp = pron.get(full_cand) if pron is not None else None
        if cp and cp.reliable and cp.source != "Entered by you":
            actual, actual_pron, best_stem = full_cand, cp, st_cand
            break

    surface = actual or f"{pre}{best_stem}"
    return surface, best_stem, actual, actual_pron


def load_prefix_stats(prefix: str, path: Optional[Path] = None) -> Dict[str, object]:
    """Read measured CMUdict prefix statistics from fitted_params.json when present."""
    p = path or model.FITTED_PARAMS_PATH
    if not prefix or not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return dict(data.get("prefixes", {}).get(prefix.lower(), {}))
    except Exception:  # noqa: BLE001
        return {}


def load_compound_params(kind: str = "compound", path: Optional[Path] = None) -> Tuple[model.Params, Dict[str, object]]:
    """Load corpus-calibrated compound weights; apply Nuclear Stress symmetry for right-headed phrases."""
    import math
    p = path or model.FITTED_PARAMS_PATH
    comp = {}
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            comp = data.get("compound", {})
        except Exception:  # noqa: BLE001
            comp = {}
    w_head = float(comp.get("w_local", 1.8))
    w_mod = float(comp.get("w_remote", 0.35))
    w_mark = float(comp.get("w_mark", 0.5))
    w_nf = float(comp.get("w_nonfinal", 0.0))
    w_ll = float(comp.get("w_left_lapse", 0.0))
    left_rate = float(comp.get("left_stress_rate") or 0.7975)
    left_rate = min(0.95, max(0.55, left_rate))
    if kind == "phrase":
        # Nuclear Stress Rule (right lexical head leads): symmetric log-odds advantage from measured compound dominance
        odds = math.log(left_rate / (1.0 - left_rate))
        par = model.Params(w_local=1.0, w_remote=round(1.0 + odds, 4), w_mark=0.0, w_nonfinal=0.0, w_left_lapse=0.0)
    else:
        par = model.Params(w_local=w_head, w_remote=w_mod, w_mark=w_mark, w_nonfinal=w_nf, w_left_lapse=w_ll)
    meta = {
        "n_cases": comp.get("n"),
        "left_stress_rate": comp.get("left_stress_rate"),
        "cv_accuracy": comp.get("cv_accuracy"),
        "source": "corpus_fit" if comp else "rule_default",
    }
    return par, meta


def prefix_empirical_prior(prefix: str, base: str, lex, wikt=None) -> Tuple[float, int, str]:
    """Compute prefix stress pull from corpus counts (+ POS sensitivity for dual prefixes)."""
    stats = load_prefix_stats(prefix)
    n_tot = int(stats.get("n", 0) or 0)
    pre_rate = float(stats.get("prefix_rate", 0.0) or 0.0)
    if n_tot == 0 and lex is not None and prefix:
        # Fast on-the-fly corpus count if prefix wasn't precomputed in fitted_params.json
        n_pre = 0
        np_syl = part_syllables(prefix, is_prefix=True)
        for w in lex.entries:
            if w.startswith(prefix) and len(w) > len(prefix) + 2 and w[len(prefix):] in lex:
                st = lex.feature(w, "stress_from_left")
                if st is not None:
                    n_tot += 1
                    if st <= np_syl:
                        n_pre += 1
        pre_rate = (n_pre / n_tot) if n_tot else 0.0

    pos = primary_pos(base, wikt)
    # Dual prefixes like over-, under-, out- attract primary stress on nouns, stay secondary on adj/verbs
    if prefix in DUAL_STRESS_PREFIXES and pos in ("adj", "verb", "adv"):
        note = f"'{prefix}-' stresses syllable 1 in {pre_rate:.0%} of {n_tot} CMUdict words overall, but usually stays secondary before {pos}s (e.g. overESTimate)."
        return round(min(0.45, pre_rate * 0.45), 3), n_tot, note
    if n_tot >= 5:
        note = f"'{prefix}-' attracts primary stress in {pre_rate:.0%} of {n_tot} CMUdict prefix+stem pairs."
        return round(pre_rate, 3), n_tot, note
    return 0.0, 0, ""


def classify_merge(w1: str, w2: str, lex, wikt=None) -> Tuple[str, str]:
    """Determine whether w1 + w2 behaves as a lexical compound (left head) or modifier+head phrase (right head)."""
    solid = f"{w1}{w2}".lower()
    if lex is not None and solid in lex:
        return "compound", f"'{solid}' is attested as a single word in CMUdict (Noun/lexical compounds usually stress the first element)."
    if wikt is not None:
        try:
            ew = wikt.lookup(solid)
            if ew:
                pos_w = primary_pos(solid, wikt)
                if pos_w in ("noun", "name"):
                    return "compound", f"'{solid}' is attested in Wiktionary as a {pos_w} compound (left constituent typically leads)."
                if pos_w in ("verb", "adj", "adv"):
                    return "phrase", f"'{solid}' is attested in Wiktionary as a {pos_w} (main stress typically stays on the second element)."
        except Exception:  # noqa: BLE001
            pass
    p1 = primary_pos(w1, wikt)
    p2 = primary_pos(w2, wikt)
    if p1 in ("adj", "adv", "prep", "det") and p2 in ("noun", "adj", "verb"):
        return "phrase", f"'{w1}' ({p1}) modifies '{w2}' ({p2}) -> Modifier + Head (Nuclear Stress Rule places main stress on '{w2}')."
    if p1 in ("noun", "name") and p2 in ("noun", "name", "verb"):
        return "compound", f"'{w1}' ({p1}) + '{w2}' ({p2}) -> Lexical compound (Compound Stress Rule places main stress on '{w1}')."
    return "compound", "Unclassified pair defaulted to lexical compound (switch Relation below to compare Phrase / right-head stress)."


def build_merge_voters(
    w1: str, w2: str, n1: int, s1: int, n2: int, s2: int,
    relatives_1: Sequence[str], relatives_2: Sequence[str],
    pron, feature: str, zipf_fn,
) -> Tuple[List[model.Base], int]:
    """Align Word 1 (local slot, left) and Word 2 (remote slot, right shifted by n1) + family voters."""
    bases: List[model.Base] = [
        model.Base(w1, s1, "local", zipf_fn(w1)),
        model.Base(w2, n1 + s2, "remote", zipf_fn(w2)),
    ]
    for r in relatives_1:
        rv = pron.feature(r, feature)
        if rv is not None and 1 <= rv <= n1:
            bases.append(model.Base(r, rv, "local", zipf_fn(r)))
    for r in relatives_2:
        rv = pron.feature(r, feature)
        if rv is not None and 1 <= rv <= n2:
            bases.append(model.Base(r, n1 + rv, "remote", zipf_fn(r)))
    return bases, n1 + n2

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


# Standard linguistic glosses only as last-resort fallback when Wiktionary affix entry is unavailable
_PREFIX_GLOSS_FALLBACK: Dict[str, str] = {
    "un": "not; opposite or reversal of",
    "re": "again; anew; back",
    "dis": "not; opposite of; undo",
    "mis": "wrongly; badly",
    "non": "not; absence of",
    "pre": "before; prior to",
    "post": "after; following",
    "over": "excessively; above normal degree",
    "under": "beneath; insufficiently",
    "super": "above; superior; extremely",
    "anti": "against; opposed to",
    "sub": "under; secondary to",
    "inter": "between; among",
    "out": "beyond; surpassing",
    "de": "reversal; removal of",
    "in": "not; lacking",
    "im": "not; lacking",
    "co": "together; joint",
    "hyper": "excessively; beyond",
    "micro": "very small; microscopic",
    "semi": "half; partly",
}

_SUFFIX_GLOSS_FALLBACK: Dict[str, Tuple[str, str]] = {
    "able": ("adj", "capable of being; suitable for"),
    "ible": ("adj", "capable of being; suitable for"),
    "ive": ("adj", "tending to; having the quality of"),
    "ion": ("noun", "action, process, or resulting state of"),
    "ation": ("noun", "action, process, or resulting state of"),
    "ition": ("noun", "action, process, or resulting state of"),
    "ity": ("noun", "state, quality, or condition of being"),
    "al": ("adj", "relating to or characterized by"),
    "ment": ("noun", "act, result, or means of"),
    "ize": ("verb", "to make, cause to become, or treat with"),
    "ify": ("verb", "to make or become"),
    "ous": ("adj", "full of; having the qualities of"),
    "ness": ("noun", "state or quality of being"),
    "less": ("adj", "without; lacking"),
    "ful": ("adj", "full of; characterized by"),
    "er": ("noun", "one who or that which performs"),
    "or": ("noun", "one who or that which performs"),
    "ly": ("adv", "in the manner of"),
}


def _short_gloss(text: Optional[str], limit: int = 120) -> Optional[str]:
    if not text:
        return None
    s = re.sub(r"\([^)]*\)", "", str(text)).strip()
    s = re.split(r"[;\n]", s)[0].strip().rstrip(".")
    if len(s) > limit:
        s = s[: limit - 3].rsplit(" ", 1)[0] + "..."
    return s or None


def _lookup_gloss(word: str, wikt=None, wordnet_fn=None, online_fn=None) -> Tuple[Optional[str], Optional[str], str]:
    """Fetch (short_gloss, pos, source_label) for a lexical word."""
    from . import wiktionary as wikt_mod
    w = (word or "").strip().lower()
    if not w:
        return None, None, ""
    if wikt is not None:
        try:
            resolved = wikt_mod.resolve_meanings(wikt, w, per_pos=3)
            for block in resolved:
                pos = block.get("pos") or None
                for it in block.get("items") or []:
                    ls = it.get("lemma_senses") or []
                    raw = ls[0] if ls else it.get("gloss")
                    if raw and not raw.lower().startswith(("plural of ", "past tense of ", "form of ")):
                        return _short_gloss(raw), pos, "Wiktionary"
        except Exception:  # noqa: BLE001
            pass
    if wordnet_fn is not None:
        try:
            senses = wordnet_fn(w, limit=1) or []
            if senses:
                return _short_gloss(senses[0].get("gloss")), senses[0].get("pos"), "WordNet"
        except Exception:  # noqa: BLE001
            pass
    if online_fn is not None:
        try:
            o = online_fn(w)
            if o and o.get("definitions"):
                return _short_gloss(o["definitions"][0]), None, "Online dictionary"
        except Exception:  # noqa: BLE001
            pass
    return None, None, ""


def _affix_gloss(affix: str, wikt=None, is_prefix: bool = False) -> Tuple[Optional[str], Optional[str], str]:
    from . import wiktionary as wikt_mod
    a = (affix or "").strip().lower().strip("-")
    if not a:
        return None, None, ""
    if wikt is not None:
        try:
            g = wikt_mod.part_meaning(wikt, f"{a}-" if is_prefix else f"-{a}")
            if g:
                pos_guess = None if is_prefix else _SUFFIX_GLOSS_FALLBACK.get(a, (None, ""))[0]
                return _short_gloss(g, 90), pos_guess, "Wiktionary"
        except Exception:  # noqa: BLE001
            pass
    if is_prefix and a in _PREFIX_GLOSS_FALLBACK:
        return _PREFIX_GLOSS_FALLBACK[a], None, "English prefix pattern"
    if (not is_prefix) and a in _SUFFIX_GLOSS_FALLBACK:
        pos_g, txt = _SUFFIX_GLOSS_FALLBACK[a]
        return txt, pos_g, "English suffix pattern"
    return None, None, ""


def suggest_affixed_meaning(
    prefix: str, base: str, suffix: str, surface: str,
    wikt=None, wordnet_fn=None, online_fn=None,
) -> Dict[str, object]:
    """Compose possible meaning(s) from combined prefix/base/suffix plus attested meaning if word exists."""
    attested_g, attested_pos, attested_src = _lookup_gloss(surface, wikt, wordnet_fn, online_fn)
    base_g, base_pos, base_src = _lookup_gloss(base, wikt, wordnet_fn, online_fn)
    pre_g, _, pre_src = _affix_gloss(prefix, wikt, is_prefix=True) if prefix else (None, None, "")
    suf_g, suf_pos, suf_src = _affix_gloss(suffix, wikt, is_prefix=False) if suffix else (None, None, "")

    out_pos = suf_pos or attested_pos or base_pos or "word"
    ingredients = []
    if prefix:
        ingredients.append({"part": f"{prefix}-", "role": "Prefix", "gloss": pre_g or "prefix modifier", "source": pre_src})
    ingredients.append({"part": base, "role": f"Base ({base_pos or 'word'})", "gloss": base_g or f"concept of '{base}'", "source": base_src or "unlisted"})
    if suffix:
        ingredients.append({"part": f"-{suffix}", "role": "Suffix", "gloss": suf_g or f"adds -{suffix}", "source": suf_src})

    base_phrase = f"'{base}' ({base_g})" if base_g else f"'{base}'"
    if prefix and suffix:
        pre_clause = pre_g or prefix
        suf_clause = suf_g or f"having the quality of (-{suffix})"
        composed = f"({out_pos}) {pre_clause.capitalize()} — {suf_clause} {base_phrase}."
    elif suffix:
        suf_clause = suf_g or f"derived from (-{suffix})"
        composed = f"({out_pos}) {suf_clause.capitalize()} {base_phrase}."
    elif prefix:
        pre_clause = pre_g or prefix
        composed = f"({out_pos}) {pre_clause.capitalize()} applied to {base_phrase}."
    else:
        composed = f"({out_pos}) {base_g or base}."

    return {
        "surface": surface,
        "pos": out_pos,
        "composed": composed,
        "attested": attested_g,
        "attested_source": attested_src,
        "ingredients": ingredients,
    }


def suggest_merge_meaning(
    w1: str, w2: str, rel_kind: str, surface: str,
    wikt=None, wordnet_fn=None, online_fn=None,
) -> Dict[str, object]:
    """Compose possible meaning for merged words w1 + w2 using semantic head-right structure."""
    solid = f"{w1}{w2}"
    attested_g, attested_pos, attested_src = _lookup_gloss(solid, wikt, wordnet_fn, online_fn)
    g1, p1, s1 = _lookup_gloss(w1, wikt, wordnet_fn, online_fn)
    g2, p2, s2 = _lookup_gloss(w2, wikt, wordnet_fn, online_fn)
    head_pos = attested_pos or p2 or "word"

    w1_phrase = f"'{w1}' ({g1})" if g1 else f"'{w1}'"
    w2_phrase = f"'{w2}' ({g2})" if g2 else f"'{w2}'"
    if rel_kind == "phrase":
        composed = f"({head_pos}) A form or sense of {w2_phrase} qualified or modified by {w1_phrase}."
    else:
        composed = f"({head_pos}) A type or instance of {w2_phrase} related to, for, or characterized by {w1_phrase}."

    ingredients = [
        {"part": w1, "role": f"Word 1 ({p1 or 'modifier'})", "gloss": g1 or f"concept of '{w1}'", "source": s1 or "unlisted"},
        {"part": w2, "role": f"Word 2 / Head ({p2 or 'head'})", "gloss": g2 or f"concept of '{w2}'", "source": s2 or "unlisted"},
    ]
    return {
        "surface": surface,
        "pos": head_pos,
        "composed": composed,
        "attested": attested_g,
        "attested_source": attested_src,
        "ingredients": ingredients,
    }

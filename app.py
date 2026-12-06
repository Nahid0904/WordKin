"""WordKin: run with   streamlit run app.py"""
import importlib.util
import random
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
import streamlit as st

from vbx import (audio, celex as celex_mod, compare, config, counterfactual, discovery, families, freq,
                 meanings, model, morphynet, online, pivot, syllables, ui, verified, wiktionary)
from vbx.lexicon import load_lexicon
from vbx.pronounce import Pronouncer

APP_NAME = "WordKin"
FEATURE = "stress_from_left"      # property tracked everywhere in the UI (stress position)

st.set_page_config(page_title=APP_NAME, page_icon="🔤", layout="wide", initial_sidebar_state="expanded")
st.markdown(f"<style>{ui.CSS}</style>", unsafe_allow_html=True)


def md(html: str) -> None:
    st.markdown(html, unsafe_allow_html=True)


# ---------- cached resources ----------
@st.cache_resource
def get_lexicon():
    return load_lexicon()


@st.cache_resource
def get_wikt():
    return wiktionary.WiktIndex.open_if_exists(config.WIKT_DB)


@st.cache_resource
def get_morphy():
    return morphynet.MorphyNet.open_if_exists(config.MORPHYNET_PATH)


@st.cache_resource
def get_celex():
    return celex_mod.CelexIndex.open_if_exists(config.CELEX_DIR)


@st.cache_data(show_spinner="Scanning the dictionary (the first run can take a minute)...")
def cached_scan(affix: str, feature: str, lex_source: str, use_wikt: bool):
    return discovery.scan_affix(
        get_lexicon(), affix, feature,
        wikt=get_wikt() if use_wikt else None,
        morphy=get_morphy() if use_wikt else None,
        celex=get_celex() if use_wikt else None,
    )


@st.cache_data(show_spinner="Looking for common word endings (a few seconds)...")
def cached_endings(lex_source: str):
    return discovery.discover_endings(get_lexicon())


@st.cache_data(show_spinner="Fitting and testing the theories (this can take a minute)...")
def cached_compare(affix, feature, lex_source, drop_amb, use_freq, max_cases, use_wikt):
    rows = cached_scan(affix, feature, lex_source, use_wikt)
    cases = compare.rows_to_cases(rows, drop_ambiguous=drop_amb, zipf_fn=freq.zipf if use_freq else None)
    total = len(cases)
    if total > max_cases:
        cases = random.Random(0).sample(cases, max_cases)
    res = compare.compare_all(cases, feature, use_freq=use_freq) if cases else None
    influence, fitted = None, {}
    if res:
        fitted = compare.params_from_rows(res["rows"])
        v = fitted.get("voting")
        if v is not None:
            influence = pivot.aggregate_influence(cases, feature, v)
    return {"summary": discovery.summarize(rows, drop_amb), "total_cases": total, "used_cases": len(cases),
            "results": res, "influence": influence, "cases": cases, "fitted": fitted}


def safe(fn):
    """Run a tab; show a readable message instead of crashing the whole app."""
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        md(ui.note("err", "Something went wrong in this tab", str(e)))
        with st.expander("Technical details (send these to your teammates)"):
            st.code(traceback.format_exc())


def set_value(key: str, value: str) -> None:
    st.session_state[key] = value


def chip_buttons(prefix: str, key: str, values, caption: str, fmt=lambda v: v, need_word: bool = False) -> None:
    values = [v for v in values if (pron.has(v) or not need_word)]
    if not values:
        return
    st.caption(caption)
    cols = st.columns(len(values))
    for c, v in zip(cols, values):
        c.button(fmt(v), key=f"{prefix}_{v}", on_click=set_value, args=(key, v))


def clean_ending(raw: str):
    a = (raw or "").strip().lower().lstrip("-")
    return a if a.isalpha() and len(a) <= 12 else None


lex = get_lexicon()
wikt = get_wikt()
morphy = get_morphy()
celex = get_celex()
EXAMPLES = ["remedy", "predict", "admire", "illustrate"]
ENDINGS = [p.affix for p in config.PATTERNS.values()]
G2P_INSTALLED = importlib.util.find_spec("g2p_en") is not None

# ---------- sidebar ----------
with st.sidebar:
    st.markdown("### Your data")
    status_items = [
        ("warn" if lex.is_sample else "ok",
         "Sample only (22 words)" if lex.is_sample else f"Pronunciations: {len(lex):,} words"),
        ("ok" if wikt else "off",
         "Meanings and word origins: ready" if wikt else "Meanings and word origins: not set up"),
        ("ok" if morphy else "off",
         "MorphyNet word families: ready" if morphy else "MorphyNet word families: not set up"),
    ]
    if celex:
        status_items.append(("ok", "CELEX2 phonology & morphology: ready"))
    md(ui.status(status_items))
    if lex.is_sample:
        md(ui.note("warn", "Test data only", "Open Start here to load the real dictionary."))
    if wikt and not (wikt.has_detail and wikt.has_ipa):
        md(ui.note("info", "Rebuild the Wiktionary index",
                   "Run  python scripts/build_wikt_index.py  once more. The new index adds pronunciations "
                   "for words missing from the main dictionary, example sentences, and full meanings."))
    st.markdown("### Options")
    drop_amb = st.checkbox("Skip words with several pronunciations", value=True,
                           help="Some words have pronunciations that disagree about stress. "
                                "Skipping them gives cleaner results.")
    has_evidence = bool(wikt or morphy or celex)
    use_wikt_scan = st.checkbox("Use Wiktionary & MorphyNet to choose bases and relatives", value=has_evidence,
                                disabled=not has_evidence,
                                help="Backs each base and relative with dictionary morphology evidence where it exists, "
                                     "instead of spelling guesses alone.")
    use_freq = False
    if freq.AVAILABLE:
        use_freq = st.checkbox("Let common words vote louder", value=False,
                               help="Weights each relative by how often people use it.")
    use_wordnet = False
    if meanings.AVAILABLE:
        use_wordnet = st.checkbox("Add WordNet meanings", value=True,
                                  help="Adds WordNet definitions, examples, and synonyms.")
    use_g2p = st.checkbox("Predict pronunciations for unknown words", value=True,
                          help="Estimates stress when no dictionary has the word. Results are marked as predictions.")
    st.caption("Light or dark mode: open the menu at the top right, then Settings.")
zf = freq.zipf if use_freq else (lambda w: None)

pron = Pronouncer(lex, wikt, use_g2p=use_g2p, celex=celex, use_online=True)
for _w, (_n, _s) in st.session_state.get("manual_pron", {}).items():
    pron.set_manual(_w, _n, _s)


# ---------- shared helpers ----------
def build_bases(base, chosen):
    bases = []
    lv = pron.feature(base, FEATURE)
    if lv is not None:
        bases.append(model.Base(base, lv, "local", zf(base)))
    for r in chosen:
        v = pron.feature(r, FEATURE)
        if v is not None:
            bases.append(model.Base(r, v, "remote", zf(r)))
    return bases


def first_meaning(word):
    if not wikt:
        return None
    try:
        for e in wikt.lookup(word):
            if e["senses"]:
                return e["senses"][0]
    except Exception:  # noqa: BLE001
        return None
    return None


def family_dot(label, top, bases, params) -> str:
    esc = lambda s: str(s).replace("\\", "\\\\").replace('"', "'")  # noqa: E731
    lines = ["digraph G {", "rankdir=LR; bgcolor=transparent;",
             'node [shape=box, style="rounded,filled", fontname="Helvetica", color="#9AA3B5", fontcolor="#172033"];',
             'edge [fontname="Helvetica", fontsize=10, color="#9AA3B5", fontcolor="#9AA3B5"];',
             f'new [label="{esc(label)}\\nlikely stress: syllable {top}", fillcolor="#FBD77A", color="#F0A202"];']
    for i, b in enumerate(bases):
        w = params.w_local if b.kind == "local" else params.w_remote
        fill = "#9FDDD8" if b.kind == "local" else "#D5DBE8"
        lines.append(f'b{i} [label="{esc(b.word)}\\nstress on syllable {b.value}", fillcolor="{fill}"];')
        lines.append(f'b{i} -> new [label="votes {b.value}  (strength {w:.2f})"];')
    lines.append("}")
    return "\n".join(lines)


def reason_text(pred, top):
    parts = []
    for c in sorted(pred.breakdown):
        words = list(pred.breakdown[c]["votes"])
        if words:
            parts.append(f"{', '.join(words[:6])}{' and others' if len(words) > 6 else ''} "
                         f"{'vote' if len(words) > 1 else 'votes'} for syllable {c}")
    if not parts:
        return "No relative votes for a position that fits this word, so only the sound-pattern preference decides."
    pens = {c: d["markedness"] for c, d in pred.breakdown.items() if d["markedness"] < 0}
    extra = ""
    if pens and len(pens) < len(pred.breakdown):
        extra = (" The general dislike of long runs of unstressed syllables also counts against syllable "
                 + ", ".join(str(c) for c in sorted(pens)) + ".")
    return "; ".join(parts).capitalize() + "." + extra


def pron_notice(p) -> None:
    if p.source == "CMU":
        return
    kind = "info" if p.reliable else "warn"
    what = {"Wiktionary IPA": "Stress was read from the IPA pronunciation in Wiktionary (US variant when available).",
            "CELEX": "Stress was read from CELEX phonology.",
            "Dictionary IPA": "Stress was read from a dictionary IPA entry.",
            "Predicted (g2p_en)": "No dictionary has this word, so a model predicted the pronunciation. Check it by ear.",
            "Predicted (rules)": "No dictionary has this word, so stress was estimated from spelling and English stress rules. Check it by ear.",
            "Entered by you": "You entered this pronunciation yourself."}.get(p.source, "")
    md(ui.note(kind, f"Pronunciation source: {p.source}", f"{what} {p.detail}".strip()))


def render_meaning_items(items) -> None:
    for i, it in enumerate(items, 1):
        tags = f"*({', '.join(it['tags'])})* " if it.get("tags") else ""
        line = f"{i}. {tags}{it['gloss']}"
        if it.get("example"):
            line += f"  \n   *Example: {it['example']}*"
        if it.get("synonyms"):
            line += f"  \n   Similar: {', '.join(it['synonyms'])}"
        if it.get("lemma"):
            ls = "; ".join(it.get("lemma_senses") or []) or "see its own entry"
            line += f"  \n   **This is a form of *{it['lemma']}*.** Meaning of {it['lemma']}: {ls}"
        st.markdown(line)


# ---------- header ----------
md(ui.hero(APP_NAME, "Type any word. See what it means, where it comes from, and which related words "
                     "shape how a new word is pronounced."))
tabs = st.tabs(["Start here", "Look up a word", "Word family", "Compare theories",
                "Find patterns", "Speak and check"])


# ---------- tab: start ----------
def tab_start():
    left, right = st.columns([3, 2], gap="large")
    with left:
        md(ui.headline("The idea in one minute"))
        st.write("Words come in families. When someone invents a new word, such as *remediable*, "
                 "they rarely build the pronunciation from scratch. They borrow it from a relative, "
                 "often a more distant one like *remedial* rather than the word it was built from, *remedy*. "
                 "Each relative acts like a voter. WordKin shows who votes for what, which vote wins, "
                 "and whether real dictionary data agrees.")
        md(ui.step(1, "Look up any word", "Meaning, origin, parts and stress for any English word."))
        md(ui.step(2, "Build a new word", "In Word family, pick a starting word and any ending, "
                      "and see how the new word is likely to be stressed."))
        md(ui.step(3, "Test it on real data", "Use Compare theories and Find patterns, "
                      "or record a speaker in Speak and check."))
    with right:
        base = next((w for w in EXAMPLES if pron.has(w)), None)
        if base:
            rels, _ = discovery.exclude_target(base, families.build_family(base, lex, wikt, morphy=morphy, celex=celex).relatives, "able")
            bases = build_bases(base, rels[:12])
            try:
                n = max(1, (pron.n_syl(base) or 1) + 2)
                pr = model.predict(bases, n, FEATURE, model.Params())
                md(ui.stress_strip(f"Live demo: {base} + able", pr.probs, n, pr.top))
                st.caption("Default settings, not fitted to data. Open Word family to explore.")
            except ValueError:
                pass
    st.divider()
    if lex.is_sample:
        md(ui.note("warn", "Load the real dictionary first",
                   "You are on a 22-word test sample. In the terminal run the command below, then restart."))
        st.code("python scripts/download_data.py", language="bash")
    else:
        md(ui.note("ok", "Real pronunciation data is loaded", f"{len(lex):,} words are ready to search."))
    md(ui.note("info", "Where pronunciations come from",
               "Main dictionary first (CMU), then Wiktionary IPA, then supplementary dictionary and predictive "
               "fallbacks for any word outside the dictionaries. Every result names its source. Comparison and "
               "scanning experiments use the main dictionary only, so their results never mix sources."))
    with st.expander("Plain-language glossary"):
        st.markdown(
            "- **Stress**: the syllable you say loudest, longest and highest, as in *re-ME-dy*.\n"
            "- **Starting word (local base)**: the word the new word is built from (*remedy* for *remediable*).\n"
            "- **Relative**: any other word in the family (*remedial*, *remediation*).\n"
            "- **Vote**: a relative's stress pattern pulls the new word toward the same pattern.\n"
            "- **Sound-pattern preference**: a general dislike of some patterns, such as long runs of unstressed syllables.\n"
            "- **Decisive**: deleting this relative would change the prediction.\n"
            "- **Share of the decision**: how much of the outcome a relative is responsible for.\n"
            "- **Word family**: words sharing a root. Testing never splits a family between fitting and scoring.\n"
            "- **Evidence**: why WordKin believes two words are related (Wiktionary entry, or only spelling).")


# ---------- tab: look up ----------
def tab_lookup():
    md(ui.step(1, "Type any English word", "If it is spelled wrongly, WordKin suggests the closest words."))
    st.session_state.setdefault("lookup", "")
    chip_buttons("lk", "lookup", ["illustrative", "remediable", "predictable", "admiration"], "Try an example:")
    word = st.text_input("Word", key="lookup", placeholder="Type a word and press Enter").strip().lower()
    if not word:
        return
    if not word.replace("-", "").replace("'", "").isalpha():
        md(ui.note("warn", "Letters only, please", "Type a single word without spaces or numbers."))
        return
    entries, resolved = [], []
    if wikt:
        try:
            entries = wikt.lookup(word)
            resolved = wiktionary.resolve_meanings(wikt, word)
        except Exception:  # noqa: BLE001
            entries, resolved = [], []
    p = pron.get(word)
    wn = meanings.wordnet_senses(word) if use_wordnet else None
    has_local_etym = any(wiktionary.parse_etymology(e)["chain"] or wiktionary.parse_etymology(e)["text"]
                         or wiktionary.parse_etymology(e)["parts"] for e in entries)
    bg_res = online.lookup_online(word) if (not resolved or not has_local_etym) else None
    if not p and not entries and not bg_res and not wn:
        md(ui.note("warn", f"Could not find '{word}'", "Check the spelling."))
        sug = lex.suggest(word)
        if sug:
            chip_buttons("sg", "lookup", sug, "Did you mean:")
        return

    md(ui.headline(word))
    st.markdown("**Meaning**")
    shown = False
    for r in resolved:
        shown = True
        md(f'<span class="vbx-pos">{ui.esc(r["pos"] or "")}</span>')
        render_meaning_items(r["items"])
        if r["total"] > len(r["items"]):
            st.caption(f"{r['total'] - len(r['items'])} more meanings are stored for this part of speech.")
    if wn:
        shown = True
        st.caption("From WordNet:")
        for s_ in wn:
            ex = f" *({s_['example']})*" if s_.get("example") else ""
            st.markdown(f"- *{s_['pos']}*: {s_['gloss']}{ex}")
    if bg_res and bg_res.get("definitions") and not resolved:
        shown = True
        for d in bg_res["definitions"]:
            st.markdown(f"- {d}")
    if not shown:
        md(ui.note("info", "No meaning available", "No recorded meaning was found for this word."))

    st.markdown("**How it sounds**")
    if p:
        md(ui.stress_pattern(p.digits, f"{len(p.digits)} syllables"))
        pron_notice(p)
        ipas = [i for e in entries for i in e.get("ipa", [])][:4]
        if not ipas and bg_res and bg_res.get("ipa"):
            ipas = bg_res["ipa"][:4]
        if ipas:
            st.caption("IPA: " + "   ".join(f"{i['ipa']} {' '.join(i['tags'])}".strip() for i in ipas))
        with st.expander("Show the raw pronunciation code"):
            st.code(p.detail or " ".join(map(str, p.digits)))
    else:
        md(ui.note("info", "No stress information",
                   f"No dictionary has a pronunciation for '{word}'. In Word family you can enter it yourself."))

    seen = set()
    etym_shown = False
    for e in entries:
        key = e.get("etymology") or ""
        info = wiktionary.parse_etymology(e)
        if key in seen or not (info["chain"] or info["text"] or info["parts"]):
            continue
        seen.add(key)
        etym_shown = True
        st.markdown("**Where it comes from**")
        if info["chain"]:
            md(ui.origin_path([{"word": e["word"], "lang": "English"}] +
                              [{"word": c["word"], "lang": c["lang"]} for c in info["chain"]]))
        if info["text"]:
            st.write(info["text"])
        if info["parts"]:
            st.markdown("**Parts of the word**")
            rows = [{"Part": x["text"],
                     "Meaning": x["gloss"] or wiktionary.part_meaning(wikt, x["text"]) or "not recorded"}
                    for x in info["parts"]]
            st.table(pd.DataFrame(rows))
    if not etym_shown and bg_res and bg_res.get("origin"):
        st.markdown("**Where it comes from**")
        st.write(bg_res["origin"])
    rel = []
    for e in entries:
        rel += e["derived"] + e["related"]
    if morphy:
        rel += morphy.relatives(word, limit=15)
    rel = [r for r in dict.fromkeys(r.lower() for r in rel if isinstance(r, str)) if r != word][:15]
    if rel:
        st.markdown("**Related words**")
        md(ui.chips([{"word": r, "kind": "remote"} for r in rel]))
    st.caption("Word histories can be uncertain or disputed. Check them against the original source.")


# ---------- tab: family ----------
def tab_family():
    default = next((w for w in EXAMPLES if pron.has(w)), next(iter(sorted(lex.entries))))
    st.session_state.setdefault("fam_base", default)
    st.session_state.setdefault("fam_end", "able")
    md(ui.step(1, "Choose a starting word and an ending",
               "The new word is the starting word plus the ending. It can be real or invented."))
    c1, c2 = st.columns(2)
    base = c1.text_input("Starting word", key="fam_base").strip().lower()
    affix = clean_ending(c2.text_input("Ending", key="fam_end", help="For example able, ive, ion, ity, ment, ness."))
    chip_buttons("fm", "fam_base", EXAMPLES, "Starting-word examples:", need_word=True)
    chip_buttons("fe", "fam_end", ENDINGS, "Ending examples:", fmt=lambda v: "-" + v)
    if not base:
        return
    if affix is None:
        md(ui.note("warn", "Check the ending", "Use letters only, up to 12, for example able."))
        return

    bp = pron.get(base)
    if bp is None:
        md(ui.note("warn", f"No pronunciation found for '{base}'",
                   "No dictionary has it. Enter it below and WordKin will use it."))
        sug = lex.suggest(base)
        if sug:
            chip_buttons("fs", "fam_base", sug, "Did you mean:")
        m1, m2, m3 = st.columns([1, 1, 1])
        mn = m1.number_input("Syllables in the starting word", min_value=1, max_value=12, value=2, key="man_n")
        ms = m2.number_input("Which syllable is stressed?", min_value=1, max_value=12, value=1, key="man_s")
        if m3.button("Use this pronunciation", key="man_use"):
            if ms > mn:
                md(ui.note("warn", "Check the numbers", "The stressed syllable cannot come after the last one."))
            else:
                st.session_state.setdefault("manual_pron", {})[base] = (int(mn), int(ms))
                st.rerun()
        return
    pron_notice(bp)
    md(ui.headline(f"{base} + {affix}"))

    md(ui.step(2, "Check the relatives", "Each ticked word gets a vote. Remove any that are not really related."))
    method = st.radio("Find relatives by", ["Dictionary evidence and spelling", "Dictionary evidence only", "Spelling only"],
                      horizontal=True, help="Wiktionary, MorphyNet, and CELEX lists are precise. Spelling guesses "
                                            "find more, but include some false relatives.")
    mode = {"Dictionary evidence and spelling": "both", "Dictionary evidence only": "wiktionary", "Spelling only": "spelling"}[method]
    if not (wikt or morphy or celex) and mode != "spelling":
        mode = "spelling"
    fam = families.build_family(base, lex, wikt, mode=mode, known=pron.has, morphy=morphy, celex=celex)
    for n in fam.notes:
        md(ui.note("info" if "prediction uses the starting word" in n else "warn", n))
    fam.relatives, dropped = discovery.exclude_target(base, fam.relatives, affix)
    if dropped:
        md(ui.note("info", f"Left out {', '.join(dropped)}",
                   "That word is the new word we are predicting, so letting it vote would give away the answer."))
    vstore = verified.load()
    fam.relatives, rejected = verified.apply(base, fam.relatives, vstore)
    if rejected:
        md(ui.note("info", f"Left out {', '.join(rejected)}", "A researcher marked these as not related."))

    def tag_of(r):
        st_ = verified.status_of(base, r, vstore)
        return "verified" if st_ == "accepted" else fam.provenance.get(r, "")
    cc1, cc2 = st.columns([3, 1])
    chosen = cc1.multiselect("Relatives that vote", fam.relatives, default=fam.relatives[:12],
                             help=f"Found by: {fam.method}.") if fam.relatives else []
    if not fam.relatives:
        cc1.caption("No dictionary relatives found; using the starting word and sound-pattern preference.")

    actual = discovery.find_derivative(base, affix, lex)
    actual_pron = pron.get(actual) if actual else None
    if actual is None:
        for cand in discovery.spell_forms(base, affix):
            cp = pron.get(cand)
            if cp and cp.reliable and cp.source != "Entered by you":
                actual, actual_pron = cand, cp
                break
    rows_end = cached_scan(affix, FEATURE, lex.source, use_wikt_scan)
    est = syllables.estimate_added(rows_end, lex, base, affix)
    if actual and actual_pron:
        n_default = len(actual_pron.digits)
        how = f"'{actual}' is a real word ({actual_pron.source}), with {n_default} syllables."
    else:
        n_default, how = (len(bp.digits) + est.added), est.how
    n_new = cc2.number_input("Syllables in the new word", min_value=1, max_value=20,
                             value=min(20, max(1, n_default)), help=how)
    st.caption(how)
    md(ui.chips([{"word": b.word, "kind": b.kind, "value": b.value, "tag": "" if b.kind == "local" else tag_of(b.word)}
                 for b in build_bases(base, chosen)]))
    if fam.relatives or rejected:
        with st.expander("Review relatives (for researchers)"):
            st.caption("Mark each relative accepted or rejected. Decisions are saved to data/verified_relations.csv "
                       "and used from then on. Rejected relatives are removed from the family.")
            table = pd.DataFrame([{"Word": r, "Evidence": fam.provenance.get(r, ""),
                                   "Status": verified.status_of(base, r, vstore),
                                   "Note": (vstore.get((base, r)) or {}).get("note", "")}
                                  for r in fam.relatives + rejected])
            edited = st.data_editor(table, hide_index=True, key=f"rev_{base}_{affix}",
                                    column_config={"Word": st.column_config.TextColumn(disabled=True),
                                                   "Evidence": st.column_config.TextColumn(disabled=True),
                                                   "Status": st.column_config.SelectboxColumn(options=list(verified.STATUSES))})
            who = st.text_input("Your initials", key="reviewer")
            if st.button("Save review", key="save_review") and edited is not None:
                n_saved = verified.save([{"base": base, "relative": r["Word"], "ending": affix, "status": r["Status"],
                                          "note": r["Note"], "reviewer": who} for _, r in edited.iterrows()])
                md(ui.note("ok", "Review saved", f"{n_saved} reviewed relationships are now on file."))
    with st.expander("What do these words mean?"):
        rows = []
        for w in [base] + list(chosen):
            m = first_meaning(w)
            if m is None and use_wordnet:
                wn_s = meanings.wordnet_senses(w, limit=1)
                m = wn_s[0]["gloss"] if wn_s else None
            if m is None:
                o = online.lookup_online(w)
                m = o["definitions"][0] if o and o.get("definitions") else None
            rows.append({"Word": w, "Meaning": m or "not available"})
        st.table(pd.DataFrame(rows))

    md(ui.step(3, "Read the result", f"How likely is each syllable of '{base} + {affix}' to carry the stress?"))
    result_area = st.container()
    with st.expander("Fine-tune the model (optional)"):
        st.caption("These sliders set how loudly each kind of word votes. The defaults are a reasonable start.")
        s1, s2, s3, s4 = st.columns(4)
        params = model.Params(
            w_local=s1.slider("Starting word's strength", 0.0, 3.0, 1.0, 0.05,
                              help="How loudly the word it is built from votes."),
            w_remote=s2.slider("Each relative's strength", 0.0, 3.0, 0.6, 0.05,
                               help="How loudly every other relative votes."),
            w_mark=s3.slider("Sound-pattern preference", 0.0, 3.0, 1.0, 0.05,
                             help="How strongly long runs of unstressed syllables are disliked."),
            lapse=int(s4.number_input("Run length that counts as too long", min_value=1, max_value=6, value=3)))
        if use_freq:
            params.w_freq = st.slider("Extra weight for common words", 0.0, 3.0, 0.5, 0.05)

    bases = build_bases(base, chosen)
    new_label = f"{base} + {affix}"
    with result_area:
        try:
            pred = model.predict(bases, int(n_new), FEATURE, params)
        except ValueError as e:
            md(ui.note("warn", "Cannot predict yet", str(e)))
            return
        st.session_state["last_pred"] = {"label": new_label, "probs": dict(pred.probs), "n_new": int(n_new),
                                         "feature": FEATURE,
                                         "relatives": [b.word for b in bases if b.kind == "remote"]}
        md(ui.headline(f"Most likely: stress on syllable {pred.top}  ({pred.probs[pred.top]:.0%})",
                       reason_text(pred, pred.top)))
        md(ui.stress_strip(new_label, pred.probs, int(n_new), pred.top))
        if pred.ignored:
            md(ui.note("info", "Some votes could not count",
                       f"{', '.join(pred.ignored)} put the stress on a syllable the new word does not have."))
        if actual and actual_pron:
            from vbx.phonology import FEATURES
            real = FEATURES[FEATURE](actual_pron.phones)
            md(ui.note("ok" if real == pred.top else "warn", f"Check against the dictionary: {actual}",
                       f"The real word has stress on syllable {real}. WordKin's top choice was syllable "
                       f"{pred.top} ({'a match' if real == pred.top else 'a miss'}), and it gave the real "
                       f"stress {pred.probs.get(real, 0):.0%}. The real word was kept out of the vote."))
        md(ui.legend())
        with st.expander("See the family as a diagram"):
            st.graphviz_chart(family_dot(new_label, pred.top, bases, params))

        md(ui.headline("Who decides?"))
        try:
            pv = pivot.analyze(bases, int(n_new), FEATURE, params)
        except ValueError as e:
            md(ui.note("warn", "Cannot work out who decides", str(e)))
            return
        if pv.markedness_decides:
            md(ui.note("info", "The sound-pattern preference alone settles this one", "No relative is decisive."))
        else:
            top = pv.rows[0]
            flips = [r["word"] for r in pv.rows if r["flips_if_removed"]]
            msg = f"{top['word']} has the biggest say, {top['shapley']:.0%} of the decision. "
            msg += (f"Deleting {' or '.join(flips[:3])} would change the prediction."
                    if flips else "No single relative is decisive: the prediction survives deleting any one of them.")
            st.write(msg)
            md(ui.power_bars(pv.rows))
        with st.expander("See the numbers"):
            pdf = pd.DataFrame(pv.rows).rename(columns={
                "word": "Word", "kind": "Role", "value": "Votes for syllable", "weight": "Strength",
                "shapley": "Share of decision", "banzhaf": "Swing chance",
                "flips_if_removed": "Decisive?", "prob_drop_if_removed": "Probability lost if deleted"})
            for col in ("Share of decision", "Swing chance", "Probability lost if deleted"):
                pdf[col] = pdf[col].astype(float).round(3)
            st.dataframe(pdf, hide_index=True)
            st.caption(f"Method: {pv.method}. 'Share of decision' is the Shapley value from voting theory "
                       "(shares add up to 100%). 'Swing chance' is the Banzhaf value. "
                       "Using them on word families is an experimental idea.")


# ---------- tab: compare ----------
def tab_compare():
    st.session_state.setdefault("cmp_end", "able")
    md(ui.headline("Which theory fits real words best?",
                   "Uses every word with the chosen ending where the relatives disagree about stress."))
    c1, c2 = st.columns([1, 1])
    affix = clean_ending(c1.text_input("Ending to test", key="cmp_end", help="For example able, ive, ion, ity."))
    max_cases = int(c2.number_input("Most cases to use (more is slower)", min_value=20, max_value=2000, value=300))
    chip_buttons("ce", "cmp_end", ENDINGS, "Ending examples:", fmt=lambda v: "-" + v)
    if affix is None:
        md(ui.note("warn", "Check the ending", "Use letters only, for example able."))
        return
    with st.expander("What are the theories being compared?"):
        st.markdown(
            "- **Voting Bases**: every relative votes, and the starting word votes loudest.\n"
            "- **Local base only**: only the word it was built from counts.\n"
            "- **Sound-pattern preference only**: relatives are ignored.\n"
            "- **Baseline**: always copy the stress of the word it was built from.\n\n"
            "These are simplified stand-ins for the published accounts, not the published models. "
            "All of them may choose any syllable of the new word.")
    if not st.button("Run the comparison", type="primary", key="runcmp"):
        md(ui.note("info", "Ready when you are", "Press the button. On the full dictionary the first run can take a minute or two."))
        return
    out = cached_compare(affix, FEATURE, lex.source, drop_amb, use_freq, max_cases, use_wikt_scan)
    sm = out["summary"]
    st.write(f"Found **{sm['pairs']}** words ending in -{affix}. **{out['used_cases']}** are informative "
             f"(relatives disagree){'; words with unreliable pronunciations were skipped' if drop_amb else ''}.")
    res = out["results"]
    if not res:
        md(ui.note("info", "No informative cases", "Try another ending."))
        return
    if res["n_families"] < 30:
        md(ui.note("warn", f"Only {res['n_families']} word families",
                   "Too few to conclude anything. The margins of error below will be very wide."))
    rows, paired = res["rows"], res["paired"]
    df = pd.DataFrame(rows)
    ok = df.iloc[:3].dropna(subset=["cv_loglik"])
    if len(ok):
        best = ok.sort_values("cv_loglik", ascending=False).iloc[0]
        beats = []
        for pr_ in paired:
            if pr_["a"] == best["model"]:
                beats.append(pr_["clear"] and pr_["mean"] > 0)
            elif pr_["b"] == best["model"]:
                beats.append(pr_["clear"] and pr_["mean"] < 0)
        clear = bool(beats) and all(beats)
        base_row = df.iloc[-1]
        md(ui.verdict(f"Best on unseen data: {best['model']}",
                      f"{best['cv_accuracy']:.0%} correct (95% range {best['cv_ci_low']:.0%} to "
                      f"{best['cv_ci_high']:.0%}), against {base_row['cv_accuracy']:.0%} for simply copying the base. "
                      + ("It beats each rival on the same words by more than chance."
                         if clear else "The difference from its rivals is within chance, so this is not a clear win.")))
    show = df.rename(columns={"model": "Theory", "n": "Cases", "cv_accuracy": "Correct on unseen data",
                              "cv_ci_low": "Low (95%)", "cv_ci_high": "High (95%)",
                              "cv_loglik": "Fit score on unseen data", "fit_accuracy": "Correct on fitting data"})
    cols = [c for c in ["Theory", "Cases", "Correct on unseen data", "Low (95%)", "High (95%)",
                        "Fit score on unseen data", "Correct on fitting data"] if c in show]
    st.dataframe(show[cols].round(3), hide_index=True)
    if paired:
        st.markdown("**Head-to-head on the same words**")
        pdf = pd.DataFrame(paired).rename(columns={"a": "Theory A", "b": "Theory B", "mean": "A minus B (per word)",
                                                   "low": "Low (95%)", "high": "High (95%)", "clear": "Clear difference?"})
        st.dataframe(pdf.round(3), hide_index=True)
    with st.expander("How to read this"):
        st.write(f"Word families (words sharing a root) are never split between fitting and scoring "
                 f"({res['note']}), and the margins of error resample whole families. "
                 "'A minus B' is how much better theory A explains each word than theory B; "
                 "a clear difference means its 95% range does not include zero.")
    inf = out["influence"]
    if inf and inf["cases"]:
        md(ui.headline("Who holds the power overall?"))
        st.write(f"Across {inf['cases']} cases, the starting word holds about **{inf['local_share']:.0%}** of the "
                 f"decision and all other relatives together **{inf['remote_share']:.0%}**. "
                 f"Deleting the starting word alone would change the outcome in {inf['local_removal_flips']} cases.")
    cases = out["cases"]
    if cases and out["fitted"]:
        md(ui.headline("Examine one word", "See what each theory predicted for a single real word."))
        pick = st.selectbox("Word", [c.derivative for c in cases])
        case = next(c for c in cases if c.derivative == pick)
        rep = counterfactual.case_report(case, FEATURE, out["fitted"])
        md(ui.note("info", f"{pick}: observed stress on syllable {rep['observed']}", rep["text"]))
        st.dataframe(pd.DataFrame(rep["rows"]).rename(columns={
            "theory": "Theory", "predicts": "Predicts syllable", "chance_of_top": "Chance of its choice",
            "chance_of_observed": "Chance of the real stress", "correct": "Correct?"}).round(3), hide_index=True)
        st.caption("This shows how well each simplified theory fits one word. It is not proof of a pseudo-cyclic "
                   "analysis: that needs verified relatives and the group's own constraints.")


# ---------- tab: discover ----------
def tab_discover():
    st.session_state.setdefault("disc_typed", "able, ive")
    md(ui.headline("Where do relatives disagree?",
                   "Scan word endings to find the cases worth a closer look. Any ending works."))
    st.markdown("**Option 1: let WordKin suggest endings**")
    sugg = cached_endings(lex.source)
    if sugg:
        with st.expander(f"See the {len(sugg)} most common endings in the dictionary"):
            st.dataframe(pd.DataFrame([{"Ending": "-" + e, "Words": c, "Example": f"{b} to {w}"}
                                       for e, c, w, b in sugg]), hide_index=True)
    picked = st.multiselect("Suggested endings to scan", [e for e, *_ in sugg], default=[e for e, *_ in sugg[:3]],
                            format_func=lambda e: "-" + e)
    st.markdown("**Option 2: type your own**")
    typed = st.text_input("Endings, separated by commas", key="disc_typed")
    endings = list(dict.fromkeys(
        [e for e in (clean_ending(t) for t in typed.split(",")) if e] + list(picked)))
    if not endings:
        md(ui.note("info", "Pick or type at least one ending"))
        return
    summary, all_rows = [], []
    for e in endings[:12]:
        rows = cached_scan(e, FEATURE, lex.source, use_wikt_scan)
        s_ = discovery.summarize(rows, drop_amb)
        backed = sum(1 for r in rows if r.base_evidence.startswith("wiktionary") or r.base_evidence in ("morphynet", "celex"))
        summary.append({"Ending": "-" + e, "Words found": s_["pairs"], "Base backed by evidence": backed,
                        "Relatives disagree": s_["split"], "Copies the base": s_["local"],
                        "Copies another relative": s_["remote"], "Neither": s_["neither"]})
        all_rows += [{"Ending": "-" + e, "New word": r.derivative, "Built from": r.base,
                      "Base evidence": r.base_evidence,
                      "Base stress": r.base_value, "New word stress": r.derived_value,
                      "Other relatives (stress)": ", ".join(f"{w}:{v}" for w, v in r.remote[:8]),
                      "Result": {"local": "copies the base", "remote": "copies another relative",
                                 "neither": "neither", "uninformative": "relatives agree"}[r.outcome],
                      "Unreliable": r.ambiguous} for r in rows]
    if len(endings) > 12:
        st.caption("Showing the first 12 endings.")
    st.dataframe(pd.DataFrame(summary), hide_index=True)
    st.caption("A base 'backed by evidence' is named in Wiktionary, MorphyNet, or CELEX. Other bases are spelling "
               "guesses. A linguist should review each case before it is treated as a finding.")
    if all_rows:
        df = pd.DataFrame(all_rows)
        view = st.radio("Show", ["Only cases where relatives disagree", "Every word found"], horizontal=True)
        if view.startswith("Only"):
            df = df[df["Result"] != "relatives agree"]
        if st.checkbox("Only cases whose base is backed by dictionary evidence", value=False, key="onlywikt"):
            df = df[df["Base evidence"].str.startswith("wiktionary") | df["Base evidence"].isin(["morphynet", "celex"])]
        if drop_amb:
            df = df[~df["Unreliable"]]
        st.dataframe(df.drop(columns=["Unreliable"]), hide_index=True)
        st.download_button("Download this table (CSV)", df.to_csv(index=False).encode("utf-8"),
                           "wordkin_discovery.csv", "text/csv")


# ---------- tab: audio ----------
def tab_audio():
    last = st.session_state.get("last_pred")
    if not last:
        md(ui.note("info", "Start in Word family", "Choose a word family first. The model's prediction is used here."))
        return
    md(ui.step(1, "Ask the speaker to say the new word",
               f"Say '{last['label']}' once, on its own, at a normal pace. It has {last['n_new']} syllables."))
    md(ui.stress_strip("What the model expects", last["probs"], last["n_new"],
                       max(last["probs"], key=last["probs"].get)))
    c1, c2 = st.columns(2)
    speaker = c1.text_input("Speaker code (not a real name)", "S01", key="spk")
    known = c2.multiselect("Which related words does the speaker know?", last["relatives"], key="known")
    md(ui.step(2, "Confirm consent"))
    if not st.checkbox("The speaker agreed to be recorded, and I will not share the audio.", key="consent"):
        md(ui.note("warn", "Consent needed", "Only record people who agreed. Research use also needs ethics approval."))
        return
    md(ui.step(3, "Record or upload", "Use the microphone, or upload a 16-bit WAV file."))
    rec = st.audio_input("Record the word") if hasattr(st, "audio_input") else None
    up = st.file_uploader("Or upload a WAV file", type=["wav"], key="wavup")
    src = rec or up
    if src is None:
        return
    x, sr = audio.read_wav_bytes(src.getvalue())
    res = audio.detect_stress(x, sr, last["n_new"])
    for w in res.warnings:
        md(ui.note("warn", w))
    if res.position is None:
        return
    p_model = last["probs"].get(res.position, 0)
    md(ui.headline(f"Detected: stress on syllable {res.position}",
                   f"The model gave that {p_model:.0%}. Confidence margin {res.confidence:.1f} "
                   "(below 0.5 means the call is close)."))
    md(ui.stress_strip("What the recording shows", {res.position: 1.0}, last["n_new"], res.position))
    with st.expander("See the measurements"):
        st.dataframe(pd.DataFrame(res.syllables).rename(columns={
            "syllable": "Syllable", "energy_db": "Loudness (dB)", "duration_s": "Length (s)",
            "f0_hz": "Pitch (Hz)"}).round(2), hide_index=True)
    st.caption("This is a pilot detector built on loudness, length and pitch. It has only been tested on synthetic "
               "signals. Check it by ear, and validate it on human-labelled recordings before research use.")
    if st.button("Save this result", key="savelog"):
        st.session_state.setdefault("log", []).append({
            "speaker": speaker, "word": last["label"], "detected": res.position,
            "confidence": round(res.confidence, 2), "model_prob_detected": round(p_model, 3),
            "known_relatives": ";".join(known)})
    log = st.session_state.get("log", [])
    if log:
        ldf = pd.DataFrame(log)
        st.dataframe(ldf, hide_index=True)
        st.download_button("Download saved results (CSV)", ldf.to_csv(index=False).encode("utf-8"),
                           "wordkin_speaker_results.csv", "text/csv")


for tab, fn in zip(tabs, [tab_start, tab_lookup, tab_family, tab_compare, tab_discover, tab_audio]):
    with tab:
        safe(fn)

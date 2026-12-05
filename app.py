"""WordKin: run with   streamlit run app.py"""
import random
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
import streamlit as st

from vbx import (audio, compare, config, discovery, families, freq, model, online, pivot, ui,
                 wiktionary)
from vbx.lexicon import load_lexicon
from vbx.phonology import FEATURES, stress_digits

st.set_page_config(page_title="WordKin", page_icon="🔤", layout="wide",
                   initial_sidebar_state="expanded")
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


@st.cache_data(show_spinner="Scanning the dictionary (the first run can take a minute)...")
def cached_scan(affix: str, feature: str, lex_source: str):
    return discovery.scan_affix(get_lexicon(), affix, feature)


@st.cache_data(show_spinner="Fitting and testing the theories (this can take a minute)...")
def cached_compare(affix, feature, lex_source, drop_amb, use_freq, max_cases):
    rows = cached_scan(affix, feature, lex_source)
    cases = compare.rows_to_cases(rows, drop_ambiguous=drop_amb, zipf_fn=freq.zipf if use_freq else None)
    total = len(cases)
    if total > max_cases:
        cases = random.Random(0).sample(cases, max_cases)
    results = compare.compare_all(cases, feature, use_freq=use_freq) if cases else []
    influence = None
    if results:
        v = results[0]
        p = model.Params(w_local=v.get("w_local") or 1.0, w_remote=v.get("w_remote") or 0.0,
                         w_mark=v.get("w_mark") or 0.0, w_freq=(v.get("w_freq") or 0.0) if use_freq else 0.0)
        influence = pivot.aggregate_influence(cases, feature, p)
    return {"summary": discovery.summarize(rows, drop_amb), "total_cases": total,
            "used_cases": len(cases), "results": results, "influence": influence}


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


def example_buttons(prefix: str, key: str, words) -> None:
    words = [w for w in words if w in lex]
    if not words:
        return
    st.caption("Try an example:")
    cols = st.columns(len(words))
    for c, w in zip(cols, words):
        c.button(w, key=f"{prefix}_{w}", on_click=set_value, args=(key, w))


lex = get_lexicon()
wikt = get_wikt()
EXAMPLES = ["remedy", "predict", "admire", "illustrate"]

# ---------- sidebar ----------
with st.sidebar:
    st.markdown("### Your data")
    items = [("warn" if lex.is_sample else "ok",
              ("Sample only (22 words)" if lex.is_sample else f"Pronunciations: {len(lex):,} words")),
             ("ok" if wikt else "off",
              "Word origins and meanings: ready" if wikt else "Word origins and meanings: not set up (optional)")]
    md(ui.status(items))
    if lex.is_sample:
        md(ui.note("warn", "Test data only", "Results here are not real. Open Start here to load the real dictionary."))

    st.markdown("### What to study")
    preset_keys = list(config.PATTERNS) + ["custom"]
    choice = st.selectbox(
        "Word ending", preset_keys,
        format_func=lambda k: (f"-{config.PATTERNS[k].affix}   ({config.PATTERNS[k].example})"
                               if k in config.PATTERNS else "Another ending..."),
        help="The ending that builds the new word, for example -able turns predict into predictable.")
    if choice == "custom":
        affix = st.text_input("Ending (spelling, no dash)", "able").strip().lower()
        feature = st.selectbox("Property to track", list(FEATURES),
                               format_func=lambda f: "Stress position from the start of the word"
                               if f == "stress_from_left" else "Stress position from the end of the word")
        added_default = st.number_input("Syllables the ending adds", min_value=0, max_value=8, value=2)
    else:
        pat = config.PATTERNS[choice]
        affix, feature, added_default = pat.affix, pat.feature, pat.added_syllables

    with st.expander("More options"):
        drop_amb = st.checkbox("Skip words with several pronunciations", value=True,
                               help="Some words have pronunciations that disagree about stress. "
                                    "Skipping them gives cleaner results.")
        use_freq = False
        if freq.AVAILABLE:
            use_freq = st.checkbox("Let common words vote louder", value=False,
                                   help="Weights each relative by how often people use it.")
        else:
            st.caption("Optional: run  pip install wordfreq  to let common words vote louder.")
        use_online = st.checkbox("Look words up online too", value=False,
                                 help="Needs internet. Uses a free dictionary service.")
zf = freq.zipf if use_freq else (lambda w: None)


# ---------- shared helpers ----------
def build_bases(base, chosen):
    bases = []
    lv = lex.feature(base, feature)
    if lv is not None:
        bases.append(model.Base(base, lv, "local", zf(base)))
    for r in chosen:
        v = lex.feature(r, feature)
        if v is not None:
            bases.append(model.Base(r, v, "remote", zf(r)))
    return bases


def family_dot(label, top, bases, params) -> str:
    esc = lambda s: str(s).replace("\\", "\\\\").replace('"', "'")  # noqa: E731
    lines = ["digraph G {", "rankdir=LR; bgcolor=transparent;",
             'node [shape=box, style="rounded,filled", fontname="Helvetica", color="#D9DEE9", fontcolor="#172033"];',
             'edge [fontname="Helvetica", fontsize=10, color="#9AA3B5", fontcolor="#5B6578"];',
             f'new [label="{esc(label)}\\nlikely stress: syllable {top}", fillcolor="#FBE3A6", color="#F0A202"];']
    for i, b in enumerate(bases):
        w = params.w_local if b.kind == "local" else params.w_remote
        fill = "#CDEBE9" if b.kind == "local" else "#E3E8F2"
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
    pens = {c: d["markedness"] for c, d in pred.breakdown.items() if d["markedness"] < 0}
    extra = ""
    if pens and len(pens) < len(pred.breakdown):
        extra = (" The general preference against long runs of unstressed syllables also counts against syllable "
                 + ", ".join(str(c) for c in sorted(pens)) + ".")
    return "; ".join(parts).capitalize() + "." + extra


# ---------- header ----------
md(ui.hero("WordKin",
           "See which related words shape how a new word is pronounced, and test it on real data."))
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
                 "Each relative acts like a voter. This tool shows who votes for what, which vote wins, "
                 "and whether real dictionary data agrees.")
        md(ui.step(1, "Pick a word", "Open Word family and choose an example or type your own."))
        md(ui.step(2, "Read the prediction", "See how likely each syllable is to carry the stress, and who decided it."))
        md(ui.step(3, "Test it on real data", "Use Compare theories and Find patterns, or record a speaker in Speak and check."))
    with right:
        base = next((w for w in EXAMPLES if w in lex), None)
        if base:
            rels, _ = discovery.exclude_target(base, families.build_family(base, lex, wikt).relatives, affix)
            bases = build_bases(base, rels[:12])
            try:
                n = max(1, (lex.n_syl(base) or 1) + int(added_default))
                pr = model.predict(bases, n, feature, model.Params())
                md(ui.stress_strip(f"Live demo: {base} + {affix}", pr.probs, n, pr.top))
                st.caption("Default settings, not fitted to data. Open Word family to explore.")
            except ValueError:
                pass
    st.divider()
    if lex.is_sample:
        md(ui.note("warn", "Load the real dictionary first (about 2 minutes)",
                   "You are on a 22-word test sample. In the VS Code terminal run the command below, "
                   "then restart the app."))
        st.code("python scripts/download_data.py", language="bash")
    else:
        md(ui.note("ok", "Real pronunciation data is loaded", f"{len(lex):,} words are ready."))
    if not wikt:
        md(ui.note("info", "Optional: add word origins and meanings",
                   "Download the Wiktionary file, then build the index once. See the README for the two commands."))
    with st.expander("Plain-language glossary"):
        st.markdown(
            "- **Stress**: the syllable you say loudest, longest and highest, as in *re-ME-dy*.\n"
            "- **Local base**: the word the new word is built from (*remedy* for *remediable*).\n"
            "- **Relative**: any other word in the family (*remedial*, *remediation*).\n"
            "- **Vote**: a relative's stress pattern pulls the new word toward the same pattern. "
            "Stronger weight means a louder vote.\n"
            "- **Sound-pattern preference**: a general dislike of some patterns, such as long runs of unstressed syllables.\n"
            "- **Decisive**: deleting this relative would change the prediction.\n"
            "- **Share of the decision**: how much of the outcome a relative is responsible for "
            "(from voting theory: the Shapley value).\n"
            "- **Unseen data test**: the model is fitted on part of the data and scored on the rest, "
            "so it cannot simply memorise the answers.")


# ---------- tab: look up ----------
def tab_lookup():
    md(ui.step(1, "Type a word", "Any English word, for example illustrative."))
    st.session_state.setdefault("lookup", "")
    example_buttons("lk", "lookup", ["illustrative", "remediable", "predictable", "admiration"])
    word = st.text_input("Word", key="lookup", placeholder="Type a word and press Enter").strip().lower()
    if not word:
        return
    if not word.replace("-", "").replace("'", "").isalpha():
        md(ui.note("warn", "Letters only, please", "Type a single word without spaces or numbers."))
        return
    pr = lex.pron(word)
    if pr:
        md(ui.stress_pattern(stress_digits(pr), f"{word}  ({len(stress_digits(pr))} syllables)"))
        with st.expander("Show the raw pronunciation code"):
            st.code(" ".join(pr))
    else:
        md(ui.note("warn", f"'{word}' is not in the pronunciation dictionary",
                   "Check the spelling, or try a related word."))
    shown = False
    if wikt:
        for e in wikt.lookup(word):
            shown = True
            info = wiktionary.parse_etymology(e)
            md(ui.headline(f"{e['word']}  ({e.get('pos') or 'word'})", e.get("gloss") or ""))
            if info["chain"]:
                md("**Where it comes from**")
                nodes = [{"word": c["word"], "lang": c["lang"]} for c in info["chain"]]
                md(ui.origin_path([{"word": e["word"], "lang": "English"}] + nodes))
            if info["text"]:
                st.write(info["text"])
            elif not info["chain"]:
                st.caption("Wiktionary has no history recorded for this entry.")
            if info["parts"]:
                md("**Parts of the word and what they mean**")
                rows = [{"Part": p["text"],
                         "Meaning": p["gloss"] or wiktionary.part_meaning(wikt, p["text"]) or "not recorded"}
                        for p in info["parts"]]
                st.table(pd.DataFrame(rows))
            else:
                st.caption("Wiktionary does not mark the parts of this word.")
    elif not use_online:
        md(ui.note("info", "Word origins and meanings are not set up yet",
                   "Pronunciation works. For history and parts of the word, add the Wiktionary data "
                   "(see Start here), or tick 'Look words up online too' in the sidebar."))
    if use_online:
        res = online.lookup_online(word)
        if res is None:
            md(ui.note("info", "The online dictionary had nothing", "You may be offline, or the word is not covered."))
        else:
            shown = True
            md(ui.headline("From the online dictionary"))
            if res["origin"]:
                st.write(f"**Origin:** {res['origin']}")
            for d in res["definitions"]:
                st.markdown(f"- {d}")
    if wikt and not shown:
        st.caption("This word has no entry in the Wiktionary index.")
    st.caption("Word histories can be uncertain or disputed. Check them against the original source.")


# ---------- tab: family ----------
def tab_family():
    default = next((w for w in EXAMPLES if w in lex), next(iter(sorted(lex.entries))))
    st.session_state.setdefault("fam_base", default)
    md(ui.step(1, "Choose the starting word", "The word your new word is built from, for example predict."))
    example_buttons("fm", "fam_base", EXAMPLES)
    base = st.text_input("Starting word", key="fam_base").strip().lower()
    if not base:
        return
    fam = families.build_family(base, lex, wikt)
    for n in fam.notes:
        md(ui.note("warn", n))
    fam.relatives, dropped = discovery.exclude_target(base, fam.relatives, affix)
    if dropped:
        md(ui.note("info", f"Left out {', '.join(dropped)}",
                   "That word is the new word we are predicting, so letting it vote would give away the answer."))
    if not fam.relatives:
        return
    new_label = f"{base} + {affix}"

    md(ui.step(2, "Check the relatives", "Each ticked word gets a vote. Remove any that are not really related."))
    c1, c2 = st.columns([3, 1])
    chosen = c1.multiselect("Relatives that vote", fam.relatives, default=fam.relatives[:12],
                            help=f"Found by: {fam.method}.")
    n_default = min(20, max(1, (lex.n_syl(base) or 1) + int(added_default)))
    n_new = c2.number_input("Syllables in the new word", min_value=1, max_value=20, value=n_default,
                            help="Adjust if the new word is longer or shorter than the default guess.")

    md(ui.step(3, "Read the result", f"How likely is each syllable of the new word '{new_label}' to be stressed?"))
    result_area = st.container()
    with st.expander("Fine-tune the model (optional)"):
        st.caption("These sliders set how loudly each kind of word votes. The defaults are a reasonable start.")
        s1, s2, s3, s4 = st.columns(4)
        params = model.Params(
            w_local=s1.slider("Local base strength", 0.0, 3.0, 1.0, 0.05,
                              help="How loudly the word it is built from votes."),
            w_remote=s2.slider("Each relative's strength", 0.0, 3.0, 0.6, 0.05,
                               help="How loudly every other relative votes."),
            w_mark=s3.slider("Sound-pattern preference", 0.0, 3.0, 1.0, 0.05,
                             help="How strongly long runs of unstressed syllables are disliked."),
            lapse=int(s4.number_input("Run length that counts as too long", min_value=1, max_value=6, value=3)))
        if use_freq:
            params.w_freq = st.slider("Extra weight for common words", 0.0, 3.0, 0.5, 0.05)

    bases = build_bases(base, chosen)
    with result_area:
        try:
            pred = model.predict(bases, int(n_new), feature, params)
        except ValueError as e:
            md(ui.note("warn", "Cannot predict yet", str(e)))
            return
        st.session_state["last_pred"] = {"label": new_label, "probs": dict(pred.probs), "n_new": int(n_new),
                                         "feature": feature,
                                         "relatives": [b.word for b in bases if b.kind == "remote"]}
        md(ui.headline(f"Most likely: stress on syllable {pred.top}  ({pred.probs[pred.top]:.0%})",
                       reason_text(pred, pred.top)))
        md(ui.stress_strip(new_label, pred.probs, int(n_new), pred.top))
        md(ui.chips([{"word": b.word, "kind": b.kind, "value": b.value} for b in bases]))
        md(ui.legend())
        with st.expander("See the family as a diagram"):
            st.graphviz_chart(family_dot(new_label, pred.top, bases, params))

        md(ui.headline("Who decides?"))
        try:
            pv = pivot.analyze(bases, int(n_new), feature, params)
        except ValueError as e:
            md(ui.note("warn", "Cannot work out who decides", str(e)))
            return
        if pv.markedness_decides:
            md(ui.note("info", "The sound-pattern preference alone settles this one",
                       "No relative is decisive."))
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
    md(ui.headline("Which theory fits real words best?",
                   f"Uses every -{affix} word in the dictionary where the relatives disagree about stress."))
    with st.expander("What are the theories being compared?"):
        st.markdown(
            "- **Voting Bases**: every relative votes, and the local base votes loudest.\n"
            "- **Local base only**: only the word it was built from counts.\n"
            "- **Sound-pattern preference only**: relatives are ignored.\n"
            "- **Baseline**: always copy the stress of the word it was built from.\n\n"
            "These are simplified stand-ins for the published accounts, not the published models.")
    max_cases = int(st.number_input("Most cases to use (more is slower)", min_value=20, max_value=2000, value=300))
    if not st.button("Run the comparison", type="primary", key="runcmp"):
        md(ui.note("info", "Ready when you are", "Press the button. On the full dictionary the first run can take a minute or two."))
        return
    out = cached_compare(affix, feature, lex.source, drop_amb, use_freq, max_cases)
    sm = out["summary"]
    st.write(f"Found **{sm['pairs']}** words ending in -{affix}. **{out['used_cases']}** are informative "
             f"(relatives disagree){'; words with unreliable pronunciations were skipped' if drop_amb else ''}.")
    if not out["results"]:
        md(ui.note("info", "No informative cases", "Try another ending in the sidebar."))
        return
    if out["used_cases"] < 30:
        md(ui.note("warn", f"Only {out['used_cases']} cases", "Too few to conclude anything. "
                   "The margins of error below will be very wide."))
    df = pd.DataFrame(out["results"])
    models = df.iloc[:3].dropna(subset=["cv_loglik"]) if "cv_loglik" in df else df.iloc[:0]
    if len(models):
        best = models.sort_values("cv_loglik", ascending=False).iloc[0]
        base_row = df.iloc[-1]
        others = models[models["model"] != best["model"]]
        overlap = len(others) and (others["cv_ci_high"].max() >= best["cv_ci_low"])
        md(ui.verdict(f"Best on unseen data: {best['model']}",
                      f"{best['cv_accuracy']:.0%} correct (95% range {best['cv_ci_low']:.0%} to {best['cv_ci_high']:.0%}), "
                      f"against {base_row['cv_accuracy']:.0%} for simply copying the base. "
                      + ("The other theories are within the margin of error, so this is not a clear win."
                         if overlap else "The gap is larger than the margin of error.")))
    show = df.rename(columns={"model": "Theory", "n": "Cases", "cv_accuracy": "Correct on unseen data",
                              "cv_ci_low": "Low (95%)", "cv_ci_high": "High (95%)",
                              "cv_loglik": "Fit score on unseen data", "fit_accuracy": "Correct on fitting data"})
    cols = [c for c in ["Theory", "Cases", "Correct on unseen data", "Low (95%)", "High (95%)",
                        "Fit score on unseen data", "Correct on fitting data"] if c in show]
    st.dataframe(show[cols].round(3), hide_index=True)
    with st.expander("How to read this"):
        st.write("'Unseen data' means the settings were fitted on other cases and then scored on these, "
                 "so the numbers cannot flatter the theory. The 95% range shows how much luck could matter. "
                 "A higher fit score (closer to zero) is better.")
    inf = out["influence"]
    if inf and inf["cases"]:
        md(ui.headline("Who holds the power overall?"))
        st.write(f"Across {inf['cases']} cases, the local base holds about **{inf['local_share']:.0%}** of the "
                 f"decision and all other relatives together **{inf['remote_share']:.0%}**. "
                 f"Deleting the local base alone would change the outcome in {inf['local_removal_flips']} cases.")


# ---------- tab: discover ----------
def tab_discover():
    md(ui.headline("Where do relatives disagree?",
                   "Scan several word endings at once to find the cases worth a closer look."))
    picks = st.multiselect("Word endings to scan", list(config.PATTERNS), default=list(config.PATTERNS)[:4],
                           format_func=lambda k: f"-{config.PATTERNS[k].affix}  ({config.PATTERNS[k].example})")
    if not picks:
        md(ui.note("info", "Pick at least one ending"))
        return
    summary, all_rows = [], []
    for k in picks:
        p = config.PATTERNS[k]
        rows = cached_scan(p.affix, p.feature, lex.source)
        s_ = discovery.summarize(rows, drop_amb)
        summary.append({"Ending": "-" + p.affix, "Words found": s_["pairs"],
                        "Relatives disagree": s_["split"], "Copies the base": s_["local"],
                        "Copies another relative": s_["remote"], "Neither": s_["neither"]})
        all_rows += [{"Ending": "-" + p.affix, "New word": r.derivative, "Built from": r.base,
                      "Base stress": r.base_value, "New word stress": r.derived_value,
                      "Other relatives (stress)": ", ".join(f"{w}:{v}" for w, v in r.remote[:8]),
                      "Result": {"local": "copies the base", "remote": "copies another relative",
                                 "neither": "neither", "uninformative": "relatives agree"}[r.outcome],
                      "Unreliable": r.ambiguous} for r in rows]
    st.dataframe(pd.DataFrame(summary), hide_index=True)
    st.caption("Relatives are guessed from spelling, so a linguist should review each case.")
    if all_rows:
        df = pd.DataFrame(all_rows)
        view = st.radio("Show", ["Only cases where relatives disagree", "Every word found"], horizontal=True)
        if view.startswith("Only"):
            df = df[df["Result"] != "relatives agree"]
        if drop_amb:
            df = df[~df["Unreliable"]]
        st.dataframe(df.drop(columns=["Unreliable"]), hide_index=True)
        st.download_button("Download this table (CSV)", df.to_csv(index=False).encode("utf-8"),
                           "vbx_discovery.csv", "text/csv")


# ---------- tab: audio ----------
def tab_audio():
    last = st.session_state.get("last_pred")
    if not last:
        md(ui.note("info", "Start in Word family", "Choose a word family first. The model's prediction is used here."))
        return
    if last["feature"] != "stress_from_left":
        md(ui.note("warn", "Not supported yet", "Audio checking works for stress counted from the start of the word."))
        return
    md(ui.step(1, "Ask the speaker to say the new word",
               f"Say '{last['label']}' once, on its own, at a normal pace. It has {last['n_new']} syllables."))
    md(ui.stress_strip("What the model expects", last["probs"], last["n_new"],
                       max(last["probs"], key=last["probs"].get)))
    c1, c2 = st.columns(2)
    speaker = c1.text_input("Speaker code (not a real name)", "S01", key="spk")
    known = c2.multiselect("Which related words does the speaker know?", last["relatives"], key="known")
    md(ui.step(2, "Confirm consent"))
    ok = st.checkbox("The speaker agreed to be recorded, and I will not share the audio.", key="consent")
    if not ok:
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
    probs_det = {res.position: 1.0}
    md(ui.stress_strip("What the recording shows", probs_det, last["n_new"], res.position))
    with st.expander("See the measurements"):
        st.dataframe(pd.DataFrame(res.syllables).rename(columns={
            "syllable": "Syllable", "energy_db": "Loudness (dB)", "duration_s": "Length (s)",
            "f0_hz": "Pitch (Hz)"}).round(2), hide_index=True)
    st.caption("This is a pilot detector built on loudness, length and pitch. Check it by ear before trusting it.")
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
                           "vbx_speaker_results.csv", "text/csv")


for tab, fn in zip(tabs, [tab_start, tab_lookup, tab_family, tab_compare, tab_discover, tab_audio]):
    with tab:
        safe(fn)

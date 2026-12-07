# WordKin (prototype)

An interactive tool for studying Lexical Conservatism and the pseudo-cycle:
when a new word is formed, which related words influence its pronunciation?

Six tabs (the first, **Start here**, explains the idea in one minute and has a glossary):
1. **Look up a word**: pronunciation, origin and history, parts and their meanings (Wiktionary).
2. **Family and voting**: the word family as a graph; every relative "votes"; live prediction.
3. **Compare models**: three simplified accounts tested on the same dictionary data.
4. **Discover patterns**: scan many affixes and list cases where relatives disagree.
5. **Speak and check**: record someone saying a new word; the tool detects the stressed syllable
   (energy, duration, pitch) and compares it with the dictionary reference or model prediction.
   Needs `streamlit>=1.40` for `st.audio_input`; otherwise upload a 16-bit WAV. External
   speech-to-text recognition is opt-in only.

Tab 2 also has **Who decides?**: for each relative, its Shapley value (share of the decision), Banzhaf
value (chance of being the swing voter) and whether deleting it flips the outcome.

## Setup (VS Code terminal)

Windows:
    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt

Mac/Linux:
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt

## Get the data

    python scripts/download_data.py                 # CMU Pronouncing Dictionary + MorphyNet (small)
    python scripts/download_data.py --wiktionary    # Wiktionary/Kaikki English (several GB)
    python scripts/build_wikt_index.py              # one-time, builds data/wikt_en.sqlite

If a download fails, fetch the file by hand (CMU: github.com/cmusphinx/cmudict, file `cmudict.dict`;
Wiktionary: kaikki.org, English JSONL) and save it in `data/` under the names in `vbx/config.py`.
The `cmudict` pip package also works as a fallback for pronunciations.
Without any data the app runs on a 22-word SAMPLE, for testing only.

## After updating from an older copy

Run `python scripts/build_wikt_index.py` once more. The new index keeps every meaning of a word
(the old one kept only the first). The app still works with the old index.

## Light and dark mode

Open the menu at the top right of the page, then Settings, then choose Light, Dark or Use system setting.
The custom styles adapt to both.

## Any word, any ending

- Look up a word: any word in Wiktionary or the pronunciation dictionary, with spelling suggestions.
- Word family: type any starting word and any ending (real or invented).
- Find patterns: WordKin suggests the most common endings in the dictionary, or type your own.

## Run

The look comes from `.streamlit/config.toml` (colours) and `vbx/ui.py` (components and CSS).
Change the design tokens at the top of `ui.py` to restyle everything.

    streamlit run app.py

## Test

    python -m unittest discover -s tests
    python tests/smoke_app.py       # runs the app against a fake Streamlit (no browser)

## How the evaluation works (and what it does not prove)

- **Full candidate space.** Every theory may choose any syllable of the new word, so none is handicapped
  by seeing only the positions its relatives happen to show.
- **Connected-family cross-validation.** Words linked by dictionary/verified morphology (falling back
  to orthographic root when unlinked) are kept in the same fold for fitting and scoring, and
  bootstrap intervals resample whole family groups.
- **Out-of-fold case reports.** Single-word inspections use models fitted without that word's family.
- **Verified vs. exploratory modes.** Compare Models and Pattern Finder support both exploratory scans
  and verified-only runs backed by `data/verified_relations.csv`.
- **CELEX2 support (optional, LDC licence required).** Place licensed files under
  `data/celex/english/epw/epw.cd` and `data/celex/english/eml/eml.cd` (do not redistribute raw CELEX data).
- **Software vs. empirical tests.** The `tests/` suite verifies software behaviour on synthetic and
  small fixtures; it is not an empirical linguistic validation.
- **Paired comparison.** Theories are compared on the same held-out words (mean per-word difference with a
  family-bootstrap 95% range). Read "clear difference" from that table, not from overlapping accuracy bars.
- **Baselines.** "Copy the base" is always reported.
- **Evidence labels.** Each base and relative is marked as backed by Wiktionary or only a spelling guess,
  and a researcher can accept or reject relatives (saved to data/verified_relations.csv).
- **Pronunciation sources.** Every pronunciation says where it came from. The experiments use the main
  dictionary only, so results never mix sources.

None of this makes the model a validated phonological analysis. The weights and the markedness rule are
still placeholders for the group's own constraints; relatives are only as good as their evidence; and there
is no independent, hand-annotated test set yet. Treat outputs as exploratory until a linguist has verified
the families and the constraints.

## What is and is not trustworthy

- The voting model is a **simplified illustration**. Weights and the markedness rule are placeholders.
  Replace them with the group's constraints and fitted values.
- Relatives are guessed from spelling unless Wiktionary lists them. Every case needs a linguist's review.
- Model comparison reports held-out family-grouped cross-validation scores alongside training-set
  fits; full-data fit accuracy is descriptive only.
- Wiktionary etymologies can be incomplete or disputed. Wiktionary text is CC BY-SA: credit it.
- MorphyNet derivational data is CC BY-SA 4.0 (Batsuren et al.).

## Adding a new pattern, property or constraint

- New affix: add a `Pattern(...)` line in `vbx/config.py`.
- New property (a vowel change, a consonant alternation, another language): add a function to
  `vbx/phonology.py` FEATURES that maps a pronunciation to a value, then optionally a markedness
  rule with `model.register_markedness("feature_name", fn)`.

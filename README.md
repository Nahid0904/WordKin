# WordKin (prototype)

An interactive tool for studying Lexical Conservatism and the pseudo-cycle:
when a new word is formed, which related words influence its pronunciation?

Six tabs (the first, **Start here**, explains the idea in one minute and has a glossary):
1. **Look up a word**: pronunciation, origin and history, parts and their meanings (Wiktionary).
2. **Family and voting**: the word family as a graph; every relative "votes"; live prediction.
3. **Compare models**: three simplified accounts tested on the same dictionary data.
4. **Discover patterns**: scan many affixes and list cases where relatives disagree.
5. **Speak it and check**: record someone saying a new word; the tool detects the stressed syllable
   (energy, duration, pitch) and compares it with the model's prediction. Needs `streamlit>=1.39`
   for the microphone button; otherwise upload a 16-bit WAV.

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

    python scripts/download_data.py                 # CMU Pronouncing Dictionary (small)
    python scripts/download_data.py --wiktionary    # Wiktionary/Kaikki English (several GB)
    python scripts/build_wikt_index.py              # one-time, builds data/wikt_en.sqlite

If a download fails, fetch the file by hand (CMU: github.com/cmusphinx/cmudict, file `cmudict.dict`;
Wiktionary: kaikki.org, English JSONL) and save it in `data/` under the names in `vbx/config.py`.
The `cmudict` pip package also works as a fallback for pronunciations.
Without any data the app runs on a 22-word SAMPLE, for testing only.

## Run

The look comes from `.streamlit/config.toml` (colours) and `vbx/ui.py` (components and CSS).
Change the design tokens at the top of `ui.py` to restyle everything.

    streamlit run app.py

## Test

    python -m unittest discover -s tests
    python tests/smoke_app.py       # runs the app against a fake Streamlit (no browser)

## How accuracy is handled (and its limits)

- Settings are fitted by a pattern search on log-likelihood, not a coarse grid.
- Tab 3 reports **cross-validated** accuracy and log-likelihood (settings fitted on other folds only),
  95% bootstrap intervals, and a "copy the base" baseline. With few cases the intervals are wide: believe them.
- Words with several pronunciations that disagree on the feature are excluded by default.
- Word frequency can weight the votes (`pip install wordfreq`).
- The model cannot be "error-free". Accuracy depends on real data, correct relatives and
  the group's actual constraints. The code checks inputs and tests its own maths, but cannot supply linguistics.
- The audio detector is tested only on synthetic signals. Validate it against human-labelled
  recordings before using it for research. CMU is American English; speakers of other varieties
  may stress differently.

## What is and is not trustworthy

- The voting model is a **simplified illustration**. Weights and the markedness rule are placeholders.
  Replace them with the group's constraints and fitted values.
- Relatives are guessed from spelling unless Wiktionary lists them. Every case needs a linguist's review.
- Model comparison fits settings on the same data it scores. It is a demo, not a test.
- Wiktionary etymologies can be incomplete or disputed. Wiktionary text is CC BY-SA: credit it.
- Online lookup (off by default) uses api.dictionaryapi.dev, which is not Oxford or Google data.

## Adding a new pattern, property or constraint

- New affix: add a `Pattern(...)` line in `vbx/config.py`.
- New property (a vowel change, a consonant alternation, another language): add a function to
  `vbx/phonology.py` FEATURES that maps a pronunciation to a value, then optionally a markedness
  rule with `model.register_markedness("feature_name", fn)`.

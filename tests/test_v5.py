import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from vbx import compare, compose, counterfactual, discovery, lexicon, model, pronounce_guide, tts_sync, ui, wiktionary, config


class TestConstraintsAndFittedParams(unittest.TestCase):
    def test_markedness_breakdown_nonfinality_and_lapse(self):
        p = model.Params(w_mark=1.0, lapse=3, w_nonfinal=1.0, w_left_lapse=1.0)
        # 4 syllables: final stress (pos 4) violates nonfinality and left-lapse
        br4 = model.markedness_breakdown("stress_from_left", 4, 4, p)
        self.assertEqual(br4["nonfinality"], -1.0)
        self.assertEqual(br4["right_lapse"], 0.0)
        self.assertEqual(br4["left_lapse"], -1.0)  # distance 3 > 2 before pos 4 -> 1 violation

        # 5 syllables: stress on syllable 1 has 2 graded right-edge lapse violations (4 trailing - 2 max gap)
        br1 = model.markedness_breakdown("stress_from_left", 1, 5, p)
        self.assertEqual(br1["nonfinality"], 0.0)
        self.assertEqual(br1["right_lapse"], -2.0)
        self.assertEqual(br1["left_lapse"], 0.0)

        # 5 syllables: stress on syllable 3 satisfies all three constraints
        br3 = model.markedness_breakdown("stress_from_left", 3, 5, p)
        self.assertEqual(br3["total"], 0.0)
        self.assertEqual(br3["nonfinality"], 0.0)
        self.assertEqual(br3["right_lapse"], 0.0)
        self.assertEqual(br3["left_lapse"], 0.0)

    def test_predict_applies_nonfinal_and_left_lapse_weights(self):
        bases = [model.Base("test", 3, "local", None)]
        p_no_nf = model.Params(w_local=1.0, w_remote=0.0, w_mark=1.0, w_nonfinal=0.0, w_left_lapse=0.0)
        p_with_nf = model.Params(w_local=1.0, w_remote=0.0, w_mark=1.0, w_nonfinal=3.0, w_left_lapse=0.5)
        r0 = model.predict(bases, 3, "stress_from_left", p_no_nf)
        r1 = model.predict(bases, 3, "stress_from_left", p_with_nf)
        self.assertLess(r1.probs[3], r0.probs[3])
        self.assertIn("nonfinality", r1.breakdown[3]["constraints"])
        self.assertIn("left_lapse", r1.breakdown[3]["constraints"])

        with self.assertRaises(TypeError):
            model.Base("test", "local", 3, "test")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            model.Base("test", 1, "badkind")

    def test_relationship_weights_and_counterfactual_explorer(self):
        bases = [
            model.Base("remedy", 1, "local", None, rel_type="local", source="local"),
            model.Base("remedial", 2, "remote", None, rel_type="morphological", source="wiktionary"),
            model.Base("remediless", 1, "remote", None, rel_type="orthographic", source="spelling"),
        ]
        # Relationship-aware params give Wiktionary morphology weight 2.5 and spelling 0.0
        p = model.Params(w_local=1.0, w_remote=0.4, w_wikt=2.5, w_spelling=0.0, w_mark=0.2)
        pr = model.predict(bases, 4, "stress_from_left", p)
        self.assertEqual(pr.top, 2)
        self.assertEqual(pr.breakdown[1]["votes"].get("remediless"), 0.0)

        cf = counterfactual.counterfactual_family_explorer(
            bases, 4, "stress_from_left", p, excluded_words=["remedial"],
        )
        self.assertEqual(cf["baseline_top"], 2)
        self.assertEqual(cf["cf_top"], 1)
        remedial_imp = next(r for r in cf["impacts"] if r["word"] == "remedial")
        self.assertTrue(remedial_imp["flips"])
        self.assertEqual(remedial_imp["source"], "wiktionary")

        svg = ui.counterfactual_family_graph_svg("remediable", cf, syl_parts=["re", "me", "di", "a"])
        self.assertIn("REMOVED", svg)
        self.assertIn("Baseline:", svg)

    def test_load_fitted_params_from_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fitted_params.json"
            payload = {
                "global": {
                    "n": 100,
                    "n_families": 40,
                    "w_local": 1.25,
                    "w_remote": 0.75,
                    "w_mark": 0.9,
                    "w_nonfinal": 1.8,
                    "w_left_lapse": 0.4,
                    "lapse": 3,
                    "cv_accuracy": 0.81,
                    "fit_accuracy": 0.84,
                },
                "by_affix": {
                    "able": {
                        "n": 30,
                        "n_families": 18,
                        "w_local": 1.5,
                        "w_remote": 0.5,
                        "w_mark": 1.1,
                        "w_nonfinal": 2.2,
                        "w_left_lapse": 0.3,
                        "lapse": 3,
                        "cv_accuracy": 0.87,
                        "fit_accuracy": 0.9,
                    }
                },
            }
            p.write_text(json.dumps(payload), encoding="utf-8")
            par, meta = model.load_fitted_params("able", path=p)
            self.assertAlmostEqual(par.w_local, 1.5)
            self.assertAlmostEqual(par.w_nonfinal, 2.2)
            self.assertEqual(meta["scope"], "-able")
            self.assertEqual(meta["n_cases"], 30)

            par_g, meta_g = model.load_fitted_params("unknownaffix", path=p)
            self.assertAlmostEqual(par_g.w_local, 1.25)
            self.assertEqual(meta_g["scope"], "global")

    def test_repo_fitted_params_json_loads(self):
        fp = ROOT / "data" / "fitted_params.json"
        self.assertTrue(fp.exists(), "data/fitted_params.json should exist")
        par, meta = model.load_fitted_params("able")
        self.assertEqual(meta["source"], "corpus_fit")
        self.assertEqual(meta["scope"], "-able")
        self.assertGreater(meta["n_cases"], 0)
        self.assertGreaterEqual(par.w_nonfinal, 0.0)


class TestConcordanceAndCompareFreeParams(unittest.TestCase):
    def test_rows_to_cases_concordance_only_filters_spelling_guesses(self):
        r_dict = discovery.Row(
            derivative="remediable",
            base="remedy",
            base_value=1,
            derived_value=2,
            n_new=5,
            remote=[("remedial", 2)],
            split=True,
            base_evidence="wiktionary-text",
            remote_src={"remedial": "wiktionary"},
        )
        r_spell = discovery.Row(
            derivative="fakewordable",
            base="fakeword",
            base_value=1,
            derived_value=2,
            n_new=4,
            remote=[("fakeish", 2)],
            split=True,
            base_evidence="spelling",
            remote_src={"fakeish": "spelling"},
        )
        all_cases = compare.rows_to_cases([r_dict, r_spell], concordance_only=False)
        conc_cases = compare.rows_to_cases([r_dict, r_spell], concordance_only=True)
        self.assertEqual(len(all_cases), 2)
        self.assertEqual([c.derivative for c in conc_cases], ["remediable"])

    def test_compare_free_includes_new_markedness_params(self):
        self.assertEqual(
            compare.FREE["voting"],
            ["w_local", "w_remote", "w_mark", "w_nonfinal", "w_left_lapse", "w_need_penult", "w_avoid_penult", "w_heavy_penult"],
        )
        self.assertEqual(
            compare.FREE["markedness"],
            ["w_mark", "w_nonfinal", "w_left_lapse", "w_need_penult", "w_avoid_penult", "w_heavy_penult"],
        )

    def test_prefix_shift_heavy_penult_and_hierarchical_fit(self):
        self.assertEqual(discovery.prefix_shift("decentralize", "centralize", "ize"), 1)
        self.assertEqual(discovery.prefix_shift("realignment", "alignment", "ment"), 1)
        self.assertEqual(discovery.prefix_shift("disadvantageous", "disadvantage", "ous"), 0)
        self.assertTrue(model.has_heavy_penult("parental", "al"))
        self.assertTrue(model.has_heavy_penult("acceptable", "able"))
        self.assertFalse(model.has_heavy_penult("natural", "al"))

        cases = [
            compare.Case("w1a", 2, [model.Base("b1", 1, "local")], 3, "g1", affix="ion"),
            compare.Case("w1b", 2, [model.Base("b2", 1, "local")], 3, "g2", affix="ion"),
            compare.Case("w2a", 1, [model.Base("b3", 1, "local")], 3, "g3", affix="ment"),
            compare.Case("w2b", 1, [model.Base("b4", 1, "local")], 3, "g4", affix="ment"),
        ]
        merged = compare.merge_cross_suffix_families(cases)
        self.assertEqual(len(merged), 4)
        _, per_aff = compare.fit_hierarchical(cases, "stress_from_left", "voting")
        self.assertIn("ion", per_aff)
        self.assertIn("ment", per_aff)
        rel_res = compare.compare_all(merged, "stress_from_left", include_rel_model=True)
        self.assertEqual(rel_res["fit_procedure"], "hierarchical")
        self.assertEqual(len(rel_res["rows"]), 5)


class _StubWikt:
    def __init__(self, entries):
        self._e = entries

    def lookup(self, w):
        return [{"word": w.lower(), **e} for e in self._e.get(w.lower(), [])]


class _StubPron:
    def __init__(self, feats, syls):
        self._f = feats
        self._s = syls

    def feature(self, w, name):
        return self._f.get(w)

    def get(self, w):
        if w not in self._s:
            return None
        n = self._s[w]
        pos = self._f.get(w, 1)
        d = [1 if i == pos else 0 for i in range(1, n + 1)]
        return type("P", (), {"digits": d, "reliable": True, "source": "stub"})()


class TestComposeAndHomeAccuracies(unittest.TestCase):
    def test_load_model_accuracies_returns_all_four_models(self):
        info = model.load_model_accuracies()
        self.assertGreater(info.get("n", 0), 0)
        self.assertIsNotNone(info.get("cv_accuracy"))
        names = [m["model"] for m in info["models"]]
        self.assertIn("Voting Bases (all relatives vote)", names)
        self.assertIn("Local base only", names)
        self.assertIn("Markedness only", names)
        self.assertIn("Baseline: copy the base", names)

    def test_prefix_cleaning_syllables_and_split(self):
        self.assertEqual(compose.clean_part("un-"), "un")
        self.assertEqual(compose.clean_part(""), "")
        self.assertIsNone(compose.clean_part("bad123"))
        self.assertEqual(compose.part_syllables("un", is_prefix=True), 1)
        self.assertEqual(compose.part_syllables("over", is_prefix=True), 2)
        parts = compose.split_prefixed_syllables("un", "predictable", 5)
        self.assertEqual(parts[0], "un")
        self.assertEqual(len(parts), 5)

    def test_merge_two_words_compound_vs_phrase_stress(self):
        wikt = _StubWikt({
            "sun": [{"pos": "noun", "senses": ["star"]}],
            "flower": [{"pos": "noun", "senses": ["bloom"]}],
            "beautiful": [{"pos": "adj", "senses": ["pretty", "lovely"]}],
            "looks": [{"pos": "noun", "senses": ["appearance"]}],
            "over": [{"pos": "adv", "senses": ["excessively"]}],
            "interesting": [{"pos": "adj", "senses": ["engaging"]}],
        })
        lex = lexicon.Lexicon({"sunflower": [["S", "AH1", "N", "F", "L", "AW2", "ER0"]]}, "stub")
        k_sf, _ = compose.classify_merge("sun", "flower", lex, wikt=wikt)
        k_bl, _ = compose.classify_merge("beautiful", "looks", lex, wikt=wikt)
        k_oi, _ = compose.classify_merge("over", "interesting", lex, wikt=wikt)
        self.assertEqual(k_sf, "compound")
        self.assertEqual(k_bl, "phrase")
        self.assertEqual(k_oi, "phrase")

        pron = _StubPron(
            {"sun": 1, "flower": 1, "beautiful": 1, "looks": 1, "over": 1, "interesting": 1},
            {"sun": 1, "flower": 2, "beautiful": 3, "looks": 1, "over": 2, "interesting": 3},
        )
        par_c, _ = compose.load_compound_params("compound")
        par_p, _ = compose.load_compound_params("phrase")

        # sun + flower -> compound: syllable 1 ("SUN") wins
        b_sf, n_sf = compose.build_merge_voters("sun", "flower", 1, 1, 2, 1, [], [], pron, "stress_from_left", lambda w: None)
        self.assertEqual(model.predict(b_sf, n_sf, "stress_from_left", par_c).top, 1)

        # beautiful + looks -> phrase: syllable 4 ("LOOKS") wins
        b_bl, n_bl = compose.build_merge_voters("beautiful", "looks", 3, 1, 1, 1, [], [], pron, "stress_from_left", lambda w: None)
        self.assertEqual(model.predict(b_bl, n_bl, "stress_from_left", par_p).top, 4)

        # over + interesting -> phrase: syllable 3 ("IN") wins
        b_oi, n_oi = compose.build_merge_voters("over", "interesting", 2, 1, 3, 1, [], [], pron, "stress_from_left", lambda w: None)
        self.assertEqual(model.predict(b_oi, n_oi, "stress_from_left", par_p).top, 3)

    def test_word_equation_prefix_and_merge(self):
        eq_pre = ui.word_equation("predict", "able", "unpredictable", prefix="un")
        self.assertIn("un-", eq_pre)
        self.assertIn("-able", eq_pre)
        eq_merge = ui.word_equation("over", "", "overinteresting", second_word="interesting")
        self.assertIn("interesting", eq_merge)

    def test_composed_meaning_predictions_and_card(self):
        wikt = _StubWikt({
            "predict": [{"pos": "verb", "senses": ["to state or tell in advance"]}],
            "unpredictable": [{"pos": "adj", "senses": ["unable to be predicted"]}],
            "over": [{"pos": "adv", "senses": ["excessively"]}],
            "interesting": [{"pos": "adj", "senses": ["arousing curiosity or attention"]}],
            "beautiful": [{"pos": "adj", "senses": ["pleasing to the senses"]}],
            "looks": [{"pos": "noun", "senses": ["appearance"]}],
        })
        m1 = compose.suggest_affixed_meaning("un", "predict", "able", "unpredictable", wikt=wikt)
        self.assertIn("predict", m1["composed"])
        self.assertEqual(m1["attested"], "unable to be predicted")
        card1 = ui.meaning_prediction_card(m1)
        self.assertIn("Possible Meaning of", card1)

        m2 = compose.suggest_merge_meaning("beautiful", "looks", "phrase", "beautiful looks", wikt=wikt)
        self.assertIn("looks", m2["composed"])
        self.assertIn("beautiful", m2["composed"])
        self.assertIsNone(m2["attested"])
        card2 = ui.meaning_prediction_card(m2)
        self.assertIn("Unlisted / newly combined form", card2)

        m3 = compose.suggest_merge_meaning("over", "interesting", "phrase", "over interesting", wikt=wikt)
        self.assertIn("interesting", m3["composed"])
        self.assertIn("over", m3["composed"])

    def test_sounds_like_accents_merged_words_and_card_html(self):
        lex = lexicon.Lexicon({
            "hello": [["HH", "AH0", "L", "OW1"], ["HH", "EH0", "L", "OW1"]],
            "beautiful": [["B", "Y", "UW1", "T", "AH0", "F", "AH0", "L"]],
            "looks": [["L", "UH1", "K", "S"]],
        }, "stub")
        wikt = _StubWikt({
            "hello": [
                {"pos": "intj", "ipa": [{"ipa": "/həˈləʊ/", "tags": ["Received-Pronunciation", "UK"]}]},
            ],
            "remediable": [
                {"pos": "adj", "ipa": [{"ipa": "/ɹəˈmidiəbəl/", "tags": []}]},
            ],
            "psychology": [
                {"pos": "noun", "ipa": [{"ipa": "/saɪˈkɑl.ə.d͡ʒi/", "tags": ["General-American"]}]},
            ],
        })
        g_in = pronounce_guide.build_sounds_like("hello", "Indian English pronunciation", lex=lex, wikt=wikt)
        self.assertEqual(g_in.bcp47, "en-IN")
        self.assertEqual(g_in.syllables, ["heh", "loh"])
        self.assertEqual(len(g_in.mouth_shapes), 2)
        self.assertEqual(g_in.visemes, [["eh"], ["alv", "oh", "oo"]])
        self.assertIn("ˈ", g_in.ipa_word)

        g_uk = pronounce_guide.build_sounds_like("hello", "British English pronunciation", lex=lex, wikt=wikt)
        self.assertEqual(g_uk.bcp47, "en-GB")
        self.assertIn("Wiktionary", g_uk.source)
        self.assertEqual(g_uk.visemes, [["uh"], ["alv", "oh", "oo"]])

        g_rem = pronounce_guide.build_sounds_like("remediable", "American English pronunciation", lex=lex, wikt=wikt)
        self.assertEqual(g_rem.syllables, ["ruh", "mee", "dee", "uh", "buhl"])
        self.assertEqual(g_rem.stress, [0, 1, 0, 0, 0])
        self.assertEqual(g_rem.visemes[1], ["bilabial", "ee"])

        g_psy = pronounce_guide.build_sounds_like("psychology", "American English pronunciation", lex=lex, wikt=wikt)
        self.assertEqual(g_psy.visemes[-1], ["pal", "ee"])

        g_merge = pronounce_guide.build_sounds_like(
            "beautiful looks", "American English pronunciation", lex=lex,
            override_stress_idx=4, constituent_words=["beautiful", "looks"],
        )
        self.assertEqual(len(g_merge.syllables), 4)
        self.assertEqual(g_merge.stress[3], 1)
        self.assertEqual(g_merge.visemes[0], ["bilabial", "ee", "oo"])
        self.assertEqual(g_merge.word_boundaries, [(0, 0), (10, 3)])

        g_orth = pronounce_guide.build_sounds_like("shooth", "American English pronunciation")
        self.assertEqual(g_orth.visemes[0], ["pal", "oo", "th"])
        self.assertTrue(g_orth.ipa_word)

        # Verify SAPI viseme expansion + DP alignment for diphthongs and syllables
        ev_raw = [
            {"t": 0.0, "v": 0, "d": 100.0},
            {"t": 137.0, "v": 12, "d": 80.0},
            {"t": 217.0, "v": 4, "d": 75.0},
            {"t": 292.0, "v": 14, "d": 90.0},
            {"t": 382.0, "v": 8, "d": 180.0},
            {"t": 562.0, "v": 0, "d": 750.0},
        ]
        exp, t0, t1 = tts_sync._expand_sapi_events(ev_raw)
        self.assertAlmostEqual(t0, 113.0)
        self.assertGreater(t1, 560.0)
        aligned, ranges = tts_sync._align_events_to_syllables(exp, [["eh"], ["alv", "oh", "oo"]])
        self.assertEqual(len(ranges), 2)
        self.assertEqual(aligned[-2]["vis"], "oh")
        self.assertEqual(aligned[-1]["vis"], "oo")

        # Verify WinRT WAV envelope syllable alignment + distinct dialect IPA
        import io, wave, numpy as np
        sr = 16000
        t = np.arange(int(0.6 * sr)) / sr
        env = np.where((t > 0.08) & (t < 0.24), 0.7, np.where((t > 0.30) & (t < 0.50), 0.9, 0.0))
        pcm = (np.sin(2 * np.pi * 220 * t) * env * 20000).astype("<i2")
        wbuf = io.BytesIO()
        with wave.open(wbuf, "wb") as ww:
            ww.setnchannels(1); ww.setsampwidth(2); ww.setframerate(sr); ww.writeframes(pcm.tobytes())
        import base64
        env_clip = tts_sync._pack_wav_envelope_clip(base64.b64encode(wbuf.getvalue()).decode("ascii"), [["eh"], ["alv", "oh", "oo"]], [0, 1])
        self.assertEqual(len(env_clip["syl_ranges"]), 2)
        self.assertGreater(env_clip["dur_ms"], 300.0)
        g_au = pronounce_guide.build_sounds_like("hello", "Australian English pronunciation", lex=lex, wikt=wikt)
        self.assertEqual(g_au.ipa_word, "hə.ˈlɐʊ")
        self.assertNotEqual(g_au.ipa_word, g_in.ipa_word)
        self.assertNotEqual(g_au.ipa_word, g_uk.ipa_word)

        html = ui.pronunciation_card_html(g_merge, uid="testcard", tts_bundle={"exact_accent": False, "word": {"wav_b64": "QQ==", "dur_ms": 100, "keys": [], "syl_ranges": []}, "syllables": []})
        self.assertIn("Sounds like", html)
        self.assertIn("Slow", html)
        self.assertIn("playSyncedAudio", html)
        self.assertIn("audio.currentTime", html)
        self.assertIn("exactBrowserVoice", html)
        self.assertIn("byoo", html)
        self.assertIn("luuks", html)


if __name__ == "__main__":
    unittest.main()

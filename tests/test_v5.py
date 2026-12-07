import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from vbx import compare, discovery, model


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
        bases = [model.Base("test", "local", 3, "test")]
        p_no_nf = model.Params(w_local=1.0, w_remote=0.0, w_mark=1.0, w_nonfinal=0.0, w_left_lapse=0.0)
        p_with_nf = model.Params(w_local=1.0, w_remote=0.0, w_mark=1.0, w_nonfinal=3.0, w_left_lapse=0.5)
        r0 = model.predict(bases, 3, "stress_from_left", p_no_nf)
        r1 = model.predict(bases, 3, "stress_from_left", p_with_nf)
        self.assertLess(r1.probs[3], r0.probs[3])
        self.assertIn("nonfinality", r1.breakdown[3]["constraints"])
        self.assertIn("left_lapse", r1.breakdown[3]["constraints"])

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
            ["w_local", "w_remote", "w_mark", "w_nonfinal", "w_left_lapse"],
        )
        self.assertEqual(
            compare.FREE["markedness"],
            ["w_mark", "w_nonfinal", "w_left_lapse"],
        )


if __name__ == "__main__":
    unittest.main()

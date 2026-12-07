import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vbx import audio, celex, compare, discovery, families, lexicon, model, morphynet, online, pivot, pronounce, syllables, ui, verified  # noqa: E402


class TestMorphyNetAndCelex(unittest.TestCase):
    def test_morphynet_bases_and_relatives(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "morphy.tsv"
            p.write_text(
                "remedy\tremedial\tN\tJ\tal\tsuffix\n"
                "remedy\tremediable\tN\tJ\table\tsuffix\n"
                "remedial\tremediation\tJ\tN\tation\tsuffix\n",
                encoding="utf-8",
            )
            m = morphynet.MorphyNet(p)
            self.assertEqual(m.bases_of("remedial", "al"), ["remedy"])
            self.assertIn("remediable", m.relatives("remedial"))
            lex = lexicon.sample_lexicon()
            self.assertEqual(discovery.choose_base("remedial", "al", lex, morphy=m), ("remedy", "morphynet"))
            fam = families.build_family("remedial", lex, morphy=m)
            self.assertEqual(fam.provenance.get("remedy"), "morphynet")

    def test_celex_official_epw_and_eml_nested(self):
        with tempfile.TemporaryDirectory() as d:
            dp = Path(d)
            (dp / "english" / "epw").mkdir(parents=True)
            (dp / "english" / "eml").mkdir(parents=True)
            # 9-column EPW layout: IdNum\Word\Cob\IdNumLemma\PronCnt\PronStatus\PhonStrsDISC\PhonCVBr\PhonSylBCLX (+ 2nd pron)
            (dp / "english" / "epw" / "epw.cd").write_text(
                "1\\remedy\\100\\10\\1\\P\\'rE-m@-dI\\[CVC][CV][CV]\\['rE][m@][dI]\n"
                "2\\contest\\50\\20\\2\\P\\'kQn-tEst\\[CVC][CVCC]\\['kQn][tEst]\\P\\k@n-'tEst\\[CVC][CVCC]\\[k@n]['tEst]\n",
                encoding="utf-8",
            )
            (dp / "english" / "eml" / "eml.cd").write_text(
                "1\\remedial\\10\\C\\2\\1\\0\\0\\0\\0\\remedy+al\n"
                "2\\remedial\\10\\C\\2\\2\\0\\0\\0\\0\\remed+ial\n",
                encoding="utf-8",
            )
            cx = celex.CelexIndex.open_if_exists(dp)
            self.assertIsNotNone(cx)
            self.assertEqual(cx.pron_digits("remedy"), [1, 0, 0])
            self.assertEqual(cx.pron_digits_all("contest"), [[1, 0], [0, 1]])
            self.assertEqual(cx.bases_of("remedial"), ["remedy", "al", "remed", "ial"])
            self.assertEqual(len(cx.analyses_of("remedial")), 2)


class TestOOVAndSilentOffline(unittest.TestCase):
    def test_oov_pronunciation_and_prefix_relatives(self):
        lex = lexicon.sample_lexicon()
        pr = pronounce.Pronouncer(lex, wikt=None, use_g2p=True, use_online=False)
        p_inv = pr.get("remedify")
        self.assertIsNotNone(p_inv)
        self.assertIn(1, p_inv.digits)
        p_rule = pr._rule_predict("unremediable")
        self.assertIsNotNone(p_rule)
        self.assertEqual(len(p_rule.digits), 6)
        self.assertIsNone(pr._rule_predict("zzzzqq"))  # no vowels -> None

        fam = families.build_family("unremedy", lex, known=pr.has)
        self.assertIn("remedial", fam.relatives)

    def test_online_fails_silently_without_raising(self):
        online._OFFLINE_UNTIL = 0.0
        online._cached_lookup.cache_clear()
        with mock.patch("urllib.request.urlopen", side_effect=OSError("offline")):
            self.assertIsNone(online.lookup_online("testwordxyz"))
            self.assertGreater(online._OFFLINE_UNTIL, 0.0)
        # While circuit breaker active, returns None immediately without calling urlopen
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("should not be called")):
            self.assertIsNone(online.lookup_online("anotherword"))
        online._OFFLINE_UNTIL = 0.0
        online._cached_lookup.cache_clear()

    def test_transcribe_fails_silently_on_non_speech(self):
        self.assertIsNone(audio.transcribe_wav_bytes(b"not-a-wav"))

    def test_decompose_word_for_cross_tab_sync(self):
        lex = lexicon.sample_lexicon()
        affs = ["able", "ive", "ion", "al"]
        self.assertEqual(discovery.decompose_word("remediable", lex, affs), ("remedy", "able"))
        self.assertEqual(discovery.decompose_word("admiration", lex, affs), ("admire", "ion"))
        self.assertIsNone(discovery.decompose_word("remedy", lex, affs))

    def test_syllabify_and_equation_rendering(self):
        self.assertEqual(syllables.syllabify_word("illustrative", 4), ["il", "lus", "tra", "tive"])
        self.assertEqual(syllables.syllabify_word("remediable", 5), ["re", "me", "di", "a", "ble"])
        self.assertEqual(syllables.syllabify_word("coffeeize", 3), ["cof", "fee", "ize"])
        eq = ui.word_equation("illustrate", "ive", "illustrative", ["il", "lus", "tra", "tive"], 2)
        self.assertIn("illustrative", eq)
        self.assertIn("LUS", eq)
        st_html = ui.stress_strip("illustrative", {1: 0.1, 2: 0.8, 3: 0.05, 4: 0.05}, 4, 2,
                                  syllables=["il", "lus", "tra", "tive"])
        self.assertIn("LUS", st_html)
        self.assertIn("most likely", st_html)

    def test_progress_bar_and_scan_callbacks(self):
        bar = ui.progress_bar(0.42, "Scanning -able", "50 matches")
        self.assertIn("42%", bar)
        self.assertIn("width:42.0%", bar)
        self.assertIn("Scanning -able", bar)
        seen = []
        lex = lexicon.sample_lexicon()
        discovery.scan_affix(lex, "able", "stress_from_left", progress=lambda f, m: seen.append(f))
        self.assertTrue(seen and seen[-1] == 1.0)

    def test_explain_difference_uses_measured_cues(self):
        sr = audio.StressResult(
            position=1,
            syllables=[
                {"syllable": 1, "energy_db": -19.0, "duration_s": 0.25, "f0_hz": 160.0},
                {"syllable": 2, "energy_db": -41.0, "duration_s": 0.18, "f0_hz": 130.0},
            ],
            confidence=6.0,
        )
        reasons = audio.explain_difference(sr, 2, word="hello", syl_parts=["hel", "lo"])
        titles = [t for t, _ in reasons]
        self.assertIn("Measured voice cues", titles)
        self.assertIn("Volume drop / trailing off", titles)
        self.assertIn("Accent & English variety", titles)
        self.assertIn("Tone, emotion & emphasis", titles)
        self.assertEqual(audio.explain_difference(sr, 1, word="hello"), [])

    def test_loading_screen_and_guide_strip(self):
        minimal = ui.loading_screen(0.42)
        self.assertIn("42%", minimal)
        self.assertIn("data:image/png;base64,", minimal)
        self.assertIn("#D81610", ui.CSS)
        self.assertIn("vbx-boot-emblem", minimal)
        self.assertIn("vbx-orb", minimal)
        self.assertNotIn("vbx-boot-steps", minimal)
        self.assertNotIn("vbx-boot-sub", minimal)
        html = ui.loading_screen(0.5, "Opening index...", [("done", "CMU"), ("active", "Wiktionary")])
        self.assertIn("50%", html)
        self.assertIn("Opening index...", html)
        self.assertIn("Wiktionary", html)
        g = ui.guide_strip([("Step 1", "Start")])
        self.assertIn("Step 1", g)
        ack = ui.dataset_acks([("CMU", "Stress lookups")])
        self.assertIn("CMU", ack)
        self.assertIn("Stress lookups", ack)
        top = ui.loading_stage_top()
        bar = ui.loading_stage_bar(1.0, prev_frac=0.92)
        self.assertIn("vbx-boot-emblem", top)
        self.assertIn("100%", bar)
        self.assertIn("--from:92.0%;--to:100.0%", bar)

    def test_research_integrity_fixes(self):
        # 1. Source-specific family modes do not bleed across sources + multi-source provenance preserved
        lex = lexicon.Lexicon({
            "able": [["EY1", "B", "AH0", "L"]],
            "ability": [["AH0", "B", "IH1", "L", "AH0", "T", "IY0"]],
            "remedy": [["R", "EH1", "M", "AH0", "D", "IY0"]],
            "remedial": [["R", "IH0", "M", "IY1", "D", "IY0", "AH0", "L"]],
            "remediable": [["R", "IH0", "M", "IY1", "D", "IY0", "AH0", "B", "AH0", "L"]],
            "ambig": [["AA1", "M", "B", "IH0", "G"], ["AA0", "M", "B", "IH1", "G"]],
        }, "t")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "m.tsv"
            p.write_text("remedy\tremedial\tN\tJ\tal\tsuffix\nremedy\tambig\tN\tN\t0\tsuffix\n", encoding="utf-8")
            m = morphynet.MorphyNet(p)
            self.assertEqual(families.build_family("remedy", lex, wikt=None, mode="wiktionary", morphy=m).relatives, [])
            fam_m = families.build_family("remedy", lex, wikt=None, mode="morphynet", morphy=m)
            self.assertIn("remedial", fam_m.relatives)
            # 2. MorphyNet introduces base candidate even if spelling rules did not generate it
            p2 = Path(d) / "m2.tsv"
            p2.write_text("able\tability\tJ\tN\tity\tsuffix\n", encoding="utf-8")
            m2 = morphynet.MorphyNet(p2)
            self.assertEqual(discovery.choose_base("ability", "ity", lex, morphy=m2), ("able", "morphynet"))
            # 3. Remote ambiguity check catches ambiguous remote voter 'ambig'
            rows = discovery.scan_affix(lex, "al", "stress_from_left", morphy=m)
            rem = [r for r in rows if r.derivative == "remedial"]
            self.assertTrue(rem and rem[0].ambiguous)
            # 4. Rejected relation in vstore is excluded from scan_affix & verified_only requires accepted
            vstore = {("remedy", "remedial"): {"status": "rejected"}}
            rows_rej = discovery.scan_affix(lex, "al", "stress_from_left", morphy=m, verified_store=vstore)
            self.assertFalse(any(r.derivative == "remedial" for r in rows_rej))
            self.assertEqual(discovery.scan_affix(lex, "al", "stress_from_left", morphy=m, verified_store=vstore, verified_only=True), [])

    def test_zero_weight_and_oof_counterfactual(self):
        rows = [{"model": compare.MODELS["voting"], "w_local": 0.0, "w_remote": 1.0, "w_mark": 0.0, "w_freq": None}]
        pr_map = compare.params_from_rows(rows)
        self.assertEqual(pr_map["voting"].w_local, 0.0)
        cases = [
            compare.Case(f"d{g}_{j}", 2, [model.Base(f"b{g}_{j}", 1, "local"), model.Base(f"r{g}_{j}", 2, "remote")], 4, f"fam{g}")
            for g in range(6) for j in range(2)
        ]
        agg = pivot.aggregate_influence(cases, "stress_from_left", pr_map["voting"])
        self.assertEqual(agg["local_share"], 0.0)
        res = compare.compare_all(cases, "stress_from_left", k=3)
        self.assertIn("d0_0", res["oof_by_case"])


if __name__ == "__main__":
    unittest.main()

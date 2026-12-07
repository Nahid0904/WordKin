import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vbx import audio, celex, discovery, families, lexicon, morphynet, online, pronounce, syllables, ui  # noqa: E402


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

    def test_celex_optional_parser(self):
        with tempfile.TemporaryDirectory() as d:
            dp = Path(d)
            (dp / "epw.cd").write_text("1\\remedy\\1\\'re-m@-di\\1\\['re][m@][di]\n", encoding="utf-8")
            (dp / "eml.cd").write_text("1\\remedial\\1\\1\\1\\1\\1\\1\\1\\1\\remedy+al\n", encoding="utf-8")
            cx = celex.CelexIndex.open_if_exists(dp)
            self.assertIsNotNone(cx)
            self.assertEqual(cx.pron_digits("remedy"), [1, 0, 0])
            self.assertIn("remedy", cx.bases_of("remedial"))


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
        html = ui.loading_screen(0.5, "Opening index...", [("done", "CMU"), ("active", "Wiktionary")])
        self.assertIn("50%", html)
        self.assertIn("Opening index...", html)
        self.assertIn("Wiktionary", html)
        g = ui.guide_strip([("Step 1", "Start")])
        self.assertIn("Step 1", g)


if __name__ == "__main__":
    unittest.main()

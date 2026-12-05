import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vbx import discovery, lexicon, ui  # noqa: E402


class TestUI(unittest.TestCase):
    def test_escapes_user_text(self):
        evil = '<script>alert("x")</script>'
        for out in (ui.chips([{"word": evil, "kind": "local", "value": 1}]),
                    ui.note("warn", evil, evil), ui.headline(evil, evil), ui.step(1, evil, evil),
                    ui.power_bars([{"word": evil, "shapley": 0.5, "flips_if_removed": True}]),
                    ui.origin_path([{"word": evil, "lang": evil}]), ui.stress_strip(evil, {1: 1.0}, 2, 1),
                    ui.verdict(evil, evil), ui.status([("ok", evil)])):
            self.assertNotIn("<script>", out)

    def test_strip_has_one_tile_per_syllable_and_one_top(self):
        h = ui.stress_strip("x", {1: 0.3, 2: 0.7}, 4, 2)
        self.assertEqual(h.count('class="vbx-tile'), 4)
        self.assertEqual(h.count("most likely"), 1)
        self.assertIn("70%", h)

    def test_power_bar_signs_and_width_clamped(self):
        h = ui.power_bars([{"word": "a", "shapley": 1.7, "flips_if_removed": False},
                           {"word": "b", "shapley": -0.2, "flips_if_removed": True}])
        self.assertIn("width:100%", h)
        self.assertIn("pushes against", h)
        self.assertIn("decisive", h)

    def test_pattern_tiles(self):
        h = ui.stress_pattern([0, 1, 2], "w")
        self.assertEqual(h.count('class="vbx-tile'), 3)


class TestLeakGuard(unittest.TestCase):
    def test_target_word_is_excluded(self):
        kept, dropped = discovery.exclude_target("remedy", ["remedial", "remediable"], "able")
        self.assertEqual(kept, ["remedial"])
        self.assertEqual(dropped, ["remediable"])
        kept, dropped = discovery.exclude_target("predict", ["prediction", "predictive"], "able")
        self.assertEqual(dropped, [])


if __name__ == "__main__":
    unittest.main()

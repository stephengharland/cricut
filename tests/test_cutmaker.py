"""Run with: .venv/bin/python3 -m unittest discover tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import cutmaker as cm

CARD = {"shape": "rect", "x": 0, "y": 0, "w": 90, "h": 50}
NAME = {"shape": "text", "font": "Helvetica", "cx": 45, "cy": 25, "fit_w": 60}


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.file = Path(self.dir.name) / "t.svg"

    def make(self, *items):
        cm.write_svg({"items": list(items)}, self.file)
        return cm.check(self.file)

    def svg(self, body, size='width="50mm" height="50mm" viewBox="0 0 50 50"'):
        self.file.write_text(f'<svg xmlns="{cm.SVG_NS}" {size}>{body}</svg>')
        return cm.check(self.file)


class Making(Case):
    def test_sample_card(self):
        design = json.loads((Path(__file__).parent.parent / "examples/name-card.json").read_text())
        w, h, layers, problems, warnings = self.make(*design["items"])
        self.assertAlmostEqual(w, 90, places=1)
        self.assertAlmostEqual(h, 100, places=1)
        self.assertEqual([l["tool"] for l in layers], ["cut", "score", "pen"])  # card at the bottom
        self.assertEqual((problems, warnings), ([], []))

    def test_text_is_outlines_at_the_asked_size(self):
        _, _, layers, problems, _ = self.make(CARD, dict(NAME, text="Ig", tool="pen", fit_w=30))
        xs = [x for pts, _ in layers[-1]["lines"] for x, _ in pts]
        self.assertAlmostEqual(max(xs) - min(xs), 30, places=1)
        self.assertNotIn("<text", self.file.read_text())
        self.assertEqual(problems, [])

    def test_script_letters_are_joined(self):
        _, _, layers, _, _ = self.make(dict(NAME, text="nnn", font="Snell Roundhand", tool="cut"))
        shape = cm.polygons([p for p, _ in layers[0]["lines"]])
        self.assertEqual(shape.geom_type, "Polygon")

    def test_grow_adds_a_border(self):
        w, _, _, problems, _ = self.make(dict(NAME, text="Hi", tool="cut", layer="backing", grow=3),
                                         dict(NAME, text="Hi", tool="cut", layer="name"))
        self.assertAlmostEqual(w, 66, places=1)
        self.assertEqual(problems, [])

    def test_each_cut_layer_gets_its_own_colour(self):
        _, _, layers, _, warnings = self.make(CARD, dict(CARD, layer="second", w=40))
        self.assertNotEqual(layers[0]["colour"], layers[1]["colour"])

    def test_missing_letter_and_font_are_explained(self):
        with self.assertRaisesRegex(cm.DesignError, "no shape for"):
            self.make(dict(NAME, text="\u0e01", font="Snell Roundhand"))
        with self.assertRaisesRegex(cm.DesignError, "No font"):
            self.make(dict(NAME, text="a", font="Nope"))

    def test_open_line_cannot_be_a_cut(self):
        with self.assertRaises(cm.DesignError):
            self.make({"shape": "line", "tool": "cut", "points": [[0, 0], [5, 5]]})


class Warnings(Case):
    def test_middle_of_a_cut_out_o_falls_out(self):
        warnings = self.make(CARD, dict(NAME, text="o", fit_w=20, hole=True))[4]
        self.assertTrue(any("sitting inside a hole" in w for w in warnings))

    def test_cut_out_i_does_not(self):
        warnings = self.make(CARD, dict(NAME, text="l", fit_w=5, hole=True))[4]
        self.assertFalse(any("sitting inside a hole" in w for w in warnings))

    def test_thin_parts(self):
        self.assertTrue(any("thinner" in w for w in self.make(dict(CARD, h=0.6))[4]))
        self.assertFalse(any("thinner" in w for w in self.make(CARD)[4]))


class Refusing(Case):
    def assertProblem(self, result, words):
        self.assertTrue(any(words in p for p in result[3]), result[3])

    def test_open_cut(self):
        self.assertProblem(self.svg('<path id="CUT-a" fill="#f00" d="M0 0H50V50"/>'), "do not join up")

    def test_live_text_and_pictures(self):
        result = self.svg('<text>hi</text><image/><path id="CUT-a" fill="#f00" d="M0 0H50V50Z"/>')
        self.assertProblem(result, "live text")
        self.assertProblem(result, "a picture")

    def test_no_real_size(self):
        self.assertProblem(self.svg("", 'width="50" height="50" viewBox="0 0 50 50"'), "no real-world size")

    def test_stretched(self):
        self.assertProblem(self.svg("", 'width="50mm" height="60mm" viewBox="0 0 50 50"'), "stretched")

    def test_too_big(self):
        self.assertProblem(self.make(dict(CARD, w=400, h=400)), "too big")

    def test_closed_score(self):
        self.assertProblem(self.svg('<path id="SCORE-a" fill="none" stroke="#00f" d="M0 0H50V50Z"/>'), "not a fold line")

    def test_fold_off_the_card(self):
        self.assertProblem(self.make(CARD, {"shape": "line", "tool": "score", "points": [[0, 25], [95, 25]]}),
                           "runs off the edge")


if __name__ == "__main__":
    unittest.main()

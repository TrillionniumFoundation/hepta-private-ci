"""Finite-horizon tests for the compiled and dense visit operators."""
import json
from pathlib import Path
import tempfile
import unittest

from . import scale_replay as replay
from . import scale_protected as protected
from .scale_visit import SCALES, Visit, PATH


class VisitTests(unittest.TestCase):
    def test_finite_adapter(self):
        for scale in SCALES:
            visit = Visit(scale)
            self.assertFalse(any(visit.seen(i) for i in range(32)))
            visited = set()
            for index in (2, 2, 31, 1, 4, 13, 2, 0, 0, 15, 10, 9, 5, 6, 5, 8):
                visit.tick(index)
                visited.add(index)
                self.assertEqual({i for i in range(32) if visit.seen(i)}, visited)
            with self.assertRaises(ValueError):
                visit.tick(0)
            for i in (-1, True, 0.0, 32):
                with self.assertRaises(ValueError):
                    visit.seen(i)
            for t in range(-1, 16):
                pulse = Visit(scale)
                self.assertEqual([pulse.step(int(i == t)) for i in range(16)],
                                 [int(0 <= t <= i) for i in range(16)])

    def test_published_coefficients(self):
        for item in json.loads(PATH.read_bytes())["scales"].values():
            zero = 0.5
            states = [zero]
            for _ in range(16):
                states = [a * x + b for x in states for a, b in zip(item["alpha"], item["beta"])]
                self.assertTrue(all(item["polarity"] * (x - states[0]) > item["threshold"]
                                    for x in states[1:]))

    def test_dense_structural_edit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "smoke").mkdir()
            p = replay.program_for("smoke")
            report = {}
            replay.evaluate(p, report, root / "smoke")
            check = protected.experiment(root, "smoke", report)
            self.assertGreater(check["two_channels_f64"]["analytic_score_bound"], 0.5)
            self.assertEqual(check["full_depth_f32"]["singles"]["correct"], 136)
            self.assertEqual(check["carrier_ablation"]["singles"]["correct"], 0)
            self.assertNotEqual(check["parent_sha256"], check["child_sha256"])


if __name__ == "__main__":
    unittest.main()

"""Smoke and counterexample checks for the bounded signed cue."""
from pathlib import Path
import tempfile
import unittest

import numpy as np

from . import scale_replay as replay
from . import scale_signed as signed
from . import scale_signed_check as check


class SignedTests(unittest.TestCase):
    def test_exact_reduction(self):
        x = np.asarray([0, -1, 0.25, 2.5, -2**-149], dtype="<f4")
        self.assertEqual(check.norm_words(x), (117 << 294) + 1)
        with self.assertRaises(ValueError):
            check.norm_words(np.asarray([np.nan], dtype="<f4"))

    def test_smoke(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "smoke").mkdir()
            p = replay.program_for("smoke")
            report = {}
            replay.evaluate(p, report, root / "smoke")
            outcome = signed.experiment(root, "smoke", report)
            self.assertEqual(outcome["prior_56"]["correct"], 56)
            self.assertEqual(outcome["offset_sweep"]["correct"], 34)
            old, _ = signed.load_manifest(root / "smoke", report, p)
            w = signed.signed_child(old, p.config)
            self.assertEqual(check.verify("smoke")["projection_sha256"],
                             replay.digest(w["input_projection.weight"]))
            self.assertGreater(signed.margin(w, p.config)["min_abs_score_bound"], 1)
            w["blocks.0.drive.weight"][1, -2] = 256
            with self.assertRaises(ValueError):
                signed.margin(w, p.config)
            events, expected = signed.sweep()
            control = signed.evaluate(w, p.config, events, expected)
            self.assertEqual(control["correct"], 2)


if __name__ == "__main__":
    unittest.main()

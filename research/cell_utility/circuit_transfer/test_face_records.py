from fractions import Fraction
import json
from pathlib import Path
import unittest


class FaceRecords(unittest.TestCase):
    def test_decoding(self):
        root = Path(__file__).parent
        lock = json.loads((root/"face_lock.json").read_bytes())
        result = json.loads((root/"face_result.json").read_bytes())
        base = json.loads((root/"projection_score.json").read_bytes())
        self.assertEqual(set(lock), set(result["cases"]))
        self.assertEqual(result["language"]["diff"], 0)
        for key, view in result["cases"].items():
            self.assertEqual(set(view), {"binary", "hidden", "joint", "shuffle"})
            for mode, scores in view.items():
                grid = lock[key][mode]["fits"]
                best = min(grid, key=lambda a: (-Fraction(a["calibrated"]), a["factor"]))
                self.assertEqual((best["factor"], best["factor"]),
                                 (scores["factor"], lock[key][mode]["selected"]))
                self.assertEqual(scores["double"], scores["linear"])
                self.assertEqual(scores["double"], scores["single"])
                self.assertEqual((scores["single"]["invalid"], scores["single"]["diff"]), (0, 0))
                for tag in ("minimum_other", "minimum_allowed"):
                    self.assertGreater(scores[tag], 0.)
                if mode == "binary":
                    for proof in best["proof"]:
                        self.assertTrue(proof["exact"] and proof["double_conditional"])
                        self.assertLess(proof["contrast_error_bound"]+proof["two_score_roundoff"],
                                        proof["tie_step"])
                    for tag, value in base[key]["ridge"].items():
                        self.assertEqual(scores["double"][tag], value)

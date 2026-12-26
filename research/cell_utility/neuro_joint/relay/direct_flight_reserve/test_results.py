from math import prod
import unittest
from .report import read
from .run import lock,digest
from .dynamic import MAX_STATES, TIMES
from .study import summarize


class VerifiedPaths(unittest.TestCase):
    def test_all(self):
        data = read("results")
        old = read("../direct_flight_float/results")
        self.assertEqual(data["source"], lock())
        self.assertEqual(data["prior"], digest(old))
        for name in ("original","exchanged"):
            d = data[name]
            self.assertEqual(d["physical"], old[name]["physical"])
            panels = d["observed"]["panels"]
            self.assertEqual(len(panels), 17)
            self.assertEqual(d["original"],summarize(panels[:1]))
            self.assertEqual(d["reordered"],summarize(panels[1:]))
            for p, previous in zip(panels,old[name]["observed"]["panels"],strict=True):
                self.assertEqual(p["product"], prod(p["counts"]))
                self.assertEqual(p["enumerated"],p["product"])
                self.assertEqual(len(p["rows"]),32)
                counts = previous["scenarios"]["paid"]["counts"]
                self.assertEqual(len(p["counts"]),counts[0])
                for j,r in enumerate(p["rows"]):
                    for k,n in zip(r["trace"],p["counts"], strict=True):
                        self.assertTrue(0 <= k < n)
                    self.assertLessEqual(r["states"], MAX_STATES[j % 4])
                    self.assertGreaterEqual(r["peak"],r["loss"])
                    self.assertGreaterEqual(r["peak"],r["before"])
                    self.assertGreaterEqual(r["peak"],r["extreme"])
                    self.assertGreaterEqual(r["extreme"],r["observed"])
                    self.assertEqual(r["observed"],previous["scenarios"]["paid"]["readings"][j][2])
                    self.assertLessEqual(r["peak"],d["observed"]["prior_bounds"][(j//4)%4][j%4])
                    if j % 4:
                        self.assertGreaterEqual(r["peak"],p["rows"][j-1]["peak"])
                        self.assertEqual(r["loss"],p["rows"][j-1]["loss"])
                    else:
                        self.assertEqual(r["peak"],r["loss"])

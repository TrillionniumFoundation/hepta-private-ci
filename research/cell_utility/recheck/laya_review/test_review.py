"""Standard-library controls. Extra positional arguments check the pinned materials."""
import importlib.util
import json
import math
from fractions import Fraction as Q
from pathlib import Path
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("laya_review_local", HERE / "review.py")
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)
SAVED = json.loads((HERE / "results.json").read_text())


def tv(p, q):
    return sum(abs(a-b) for a, b in zip(p, q))/2


def softmax(logits):
    a = [math.exp(x-max(logits)) for x in logits]
    return [x/sum(a) for x in a]


class Controls(unittest.TestCase):
    def test_outward(self):
        for x in [Q(-1, 3), Q(2, 17), Q(4), Q(1, 10**40)]:
            a, b = map(Q, review.show((x, x)))
            self.assertLessEqual(a, x)
            self.assertGreaterEqual(b, x)
            self.assertLessEqual(b-a, Q(1, 10**21))
            self.assertLessEqual(review.root(abs(x))**2, abs(x))
            self.assertGreaterEqual(review.root(abs(x), True)**2, abs(x))

    def test_gram_held_coordinates(self):
        # Synthetic unit parent (1,0) and child (5/4,1/2).
        E, F = Q(5, 16), Q(85, 16)
        g, distance, _, _ = review.geometry(review.root(E), review.root(F), E)
        for name, expected in [("s_star", Q(20, 29)), ("D_star", review.root(Q(4, 29)))]:
            a, b = map(Q, g[name])
            self.assertLessEqual(a, expected)
            self.assertGreaterEqual(b, expected)
        for s in map(Q, review.MENU):
            v = (5*s/4-1)**2 + (s/2)**2
            a, b = distance(s)
            self.assertLessEqual(a*a, v)
            self.assertGreaterEqual(b*b, v)
        with self.assertRaises(ValueError):
            review.geometry(Q("0.5"), Q("3.8"), Q(1))

    def test_reported_rows(self):
        rows = SAVED["aggregate"]["menu"]
        self.assertEqual(len(rows), 14)
        for item in rows:
            lo, hi = map(Q, item["storage_min_error_with_row_gate"])
            self.assertGreaterEqual(lo, 0)
            self.assertGreaterEqual(hi, lo)
            self.assertEqual(item["direct_row_inside"],
                             item["scale"] in ["1", "4095/4096", "4097/4096"])
            if not item["direct_row_inside"]:
                self.assertGreater(lo, Q("0.49"))
            self.assertLess(hi-lo, Q("1e-6"))

    def test_conditional_window(self):
        t = SAVED["aggregate"]["conditional_window"]
        threshold = Q(t["illustrative_raw_TV_cutoff"])
        self.assertEqual(sum(a["steps"] for a in t["boundary"].values()), 91)
        for edge in t["boundary"].values():
            self.assertLess(Q(edge["TV"][1]), threshold)
            self.assertGreater(Q(edge["next_TV"][0]), threshold)
        self.assertGreater(int(t["lattice_spacing_lower"]), 2*int(t["possible_radius_upper"]))
        self.assertLess(Q(t["direct_gate_upper_for_window"]), review.ROW_CAP)

    def test_power_bound_binary(self):
        # Independent sample against an exact stationary point enclosure.
        a, b = review.scale_tv(Q(2), 2)
        peak = max(abs(p*p/(p*p+(1-p)**2)-p) for p in (i/5000 for i in range(5001)))
        self.assertLessEqual(peak, float(b))
        self.assertLess(float(a)-peak, 1e-6)
        self.assertEqual((a, b), review.scale_tv(Q(1, 2), 2))
        with self.assertRaises(ValueError):
            review.scale_tv(Q(0))

    def test_tv_sharp_and_act_ambiguous(self):
        for d in (.1, 1, 6):
            p, q = softmax([0, d/2]), softmax([d, d/2])
            self.assertAlmostEqual(tv(p, q), math.tanh(d/4))
        p, q = (max(softmax([0, z])) for z in (1, .5))
        m = p-.68
        self.assertGreater(m, 0)
        self.assertLess(q-.68, 0)
        # Different affine heads with the same initial margin and opposite outcomes.
        self.assertEqual(0*p+m, m)
        self.assertGreater(0*q+m, 0)
        # Holding the mask fixed need not preserve a valid-only translation.
        self.assertGreater(tv(softmax([-10000, -10000]),
                              softmax([-9999, -10000])), .2)

    def test_brier_boundary(self):
        # Binary equality example for the RMS triangle inequality.
        wrong, shift = Q(3, 5), Q(1, 16)
        p = [1-wrong, wrong]
        q = [1-wrong-shift, wrong+shift]
        self.assertEqual(tv(p, q), shift)
        def score(prob):
            return (prob[0]-1)**2 + prob[1]**2
        self.assertEqual(score(q)-score(p), 4*wrong*shift + 2*shift**2)

    def test_native_numerators(self):
        ex = SAVED["native"]
        n, t = 2**23, 2**24
        self.assertEqual(ex["denom"], n*t)
        self.assertEqual(max(abs(ex["B_num"] * a - n*b)
                             for a, b in zip(ex["A_num"], (t, t+129))), 250)
        self.assertEqual(ex["staged_words"][1]-ex["staged_words"][0], 1)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        args = sys.argv[1:]
        fresh = review.review(args[0])
        review.require(fresh == SAVED["aggregate"], "aggregates differ")
        out = subprocess.check_output([str(Path(args[1]).resolve())])
        review.require(json.loads(out) == SAVED["native"], "native differs")
        print("Pinned projections and native replay verified.")
        sys.argv = sys.argv[:1]
    unittest.main()

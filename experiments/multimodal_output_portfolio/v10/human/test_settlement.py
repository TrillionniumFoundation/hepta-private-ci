"""评分栏分离与错配检验。"""
import itertools
import json
from pathlib import Path
import sys
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import generated as g
import budget as b
import settlement as st


class Settlement(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(8492)
        self.z = [rng.integers(1, 6, size=(13, 2, 3)) for _ in range(2)]
        self.tree = [(2, 0, 0, t, 0, int(t < 2)) for t in range(5)]

    def test_no_feedback_leakage(self):
        laws = {}
        for name in ("different", "replacement", "same"):
            laws[name] = [st.reserve(x, name) for x in self.z]
        for x, a, w, c in zip(self.z, *laws.values()):
            np.testing.assert_allclose(g.joint(x), a, atol=1.e-15, rtol=0.)
            np.testing.assert_allclose(w, (2 * a + c) / 3, atol=1.e-15, rtol=0.)
        t = st.independent(laws["different"], self.tree)
        obs = st.charge(t, "ontime", 2)
        np.testing.assert_allclose(obs, b.score(laws["different"], self.tree, 3, .005, .005)[0],
                                   atol=1.e-14, rtol=0.)

    def test_paired_slots(self):
        x, y = self.z
        n = len(x)
        for p, h in st.SLOTS:
            mapped = [st.common(self.z, self.tree, p, h, mode) for mode in (False, True)]
            dummy = np.zeros_like(mapped[0])
            wrong = np.zeros_like(dummy)
            for i, j in itertools.product(range(n), repeat=2):
                switch = int(y[i, 0, p] < 3)
                val = np.exp(g.ETA * g.loss(0.)[x[j, 0, h]-1, y[j, switch, h]-1])
                if i == j:
                    dummy[i, 1 + switch] = val
                else:
                    wrong[i, 1 + switch] += val / (n - 1)
            np.testing.assert_allclose(mapped[0], dummy, atol=1.e-14, rtol=0.)
            np.testing.assert_allclose(mapped[1], wrong, atol=1.e-14, rtol=0.)

    def test_always_keep(self):
        x, y = self.z
        no = [(2, 0, 2, 0, 0, 0)]
        keep = [(0, s, 0, t, 0, 0) for s in range(5) for t in range(5)]
        for key in ("different", "replacement", "same"):
            laws = [st.reserve(z, key) for z in (x, y)]
            np.testing.assert_allclose(st.independent(laws, no).sum(1), st.independent(laws, keep).sum(1),
                                       atol=1.e-14, rtol=0.)
        for p, h in st.SLOTS:
            np.testing.assert_allclose(st.common(self.z, no, p, h).sum(1),
                                       st.common(self.z, keep, p, h).sum(1), atol=1.e-14, rtol=0.)

    def test_archive(self):
        check = json.loads((HERE / "settlement_results.json").read_text())
        primary = json.loads((HERE / "budget_results.json").read_text())["main"]
        self.assertLess(check["ex_ante_error"], 1.e-12)
        for key in ("fixed", "single", "rule", "dynamic", "neutral"):
            self.assertAlmostEqual(check["different"]["ontime"]["score"][key], primary["test"][key])
        for mode in ("common", "different"):
            for key, no in check[mode]["free"]["score"].items():
                run = check[mode]["ontime"]["score"][key]
                full = check[mode]["reserved"]["score"][key]
                self.assertTrue(no <= run + 1.e-13 and run <= full + 1.e-13)


if __name__ == "__main__":
    unittest.main()

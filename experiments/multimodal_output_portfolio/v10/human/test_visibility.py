"""公开信息分组的穷举与归档一致性。"""
import hashlib
import itertools
import json
from pathlib import Path
import sys
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import generated as g
import information as h
import visibility as v


class Public(unittest.TestCase):
    def test_coarse_action(self):
        rng = np.random.default_rng(4165)
        for mode in ("hidden", "continue", "identity", "first"):
            for _ in range(4):
                p = rng.dirichlet(np.ones(5))
                signal = rng.uniform(.63, 1.46, size=(5, 3)) * p[:, None]
                def independent(choices):
                    if mode == "hidden":
                        groups = [0] * 5
                    elif mode == "continue":
                        groups = [int(index != 0) for index in choices]
                    elif mode == "identity":
                        groups = list(choices)
                    else:
                        groups = list(range(5))
                    total = 0.
                    for key in set(groups):
                        rows = [i for i, tag in enumerate(groups) if tag == key]
                        mass = sum(p[i] for i in rows)
                        z = sum(signal[i, choices[i]] for i in rows) / mass
                        y = .42 + .58 * (.42 + .58 / z)
                        total += mass / y
                    return 1. / (.42 + .58 / total)
                true = min(independent(choice) for choice in itertools.product(range(3), repeat=5))
                actions, result = v.decision(signal, p, 3, mode)
                self.assertAlmostEqual(result, true, places=12)
                self.assertAlmostEqual(result, independent(actions), places=12)

    def test_limiting_models(self):
        rng = np.random.default_rng(966)
        data = tuple(g.joint(rng.integers(1, 6, (45, s, 3))) for s in (3, 2))
        p = g.estimate(*data, np.ones((5, 5)))
        z = h.moments(data, 3, .005)
        values = [v.solve(z, p, mode)[0] for mode in v.MODES]
        self.assertTrue(np.all(np.diff(values) < 1.e-12))
        _, inner = h.solve(z, p, False)
        self.assertAlmostEqual(values[0], h.aggregate(h.aggregate(h.aggregate(inner))), places=12)
        _, inner = h.solve(z, p, True)
        self.assertAlmostEqual(values[-1], h.aggregate(inner), places=12)

    def test_perspective(self):
        rng = np.random.default_rng(1)
        for _ in range(30):
            prob = rng.dirichlet(np.ones(9), size=2)
            w = prob * rng.uniform(.5, 1.3, size=(2, 9))
            alpha = rng.dirichlet(np.ones(2))
            z = h.aggregate(v.twice(w, prob).sum(-1))
            mixed = h.aggregate(v.twice(alpha @ w, alpha @ prob).sum())
            self.assertGreaterEqual(mixed, alpha @ z - 1.e-13)

    def test_files(self):
        archive = json.loads((HERE / "visibility_results.json").read_text())
        for setting in ("priced", "free"):
            for key in v.MODES:
                result = archive[setting][key]
                scores = [result["cross"][k] for k in v.MODES]
                self.assertTrue(np.all(np.diff(scores) > -1.e-12))
                self.assertEqual(result["observed"], result["cross"][key])
        if (HERE / "verification.json").exists():
            archive = json.loads((HERE / "verification.json").read_text())
            self.assertEqual(archive["count"], 10)
            for name, hashes in archive["results"].items():
                for suffix, key in ((".py", "source_sha256"), ("_results.json", "archive_sha256")):
                    self.assertEqual(hashlib.sha256((HERE / (name + suffix)).read_bytes()).hexdigest(),
                                     hashes[key])


if __name__ == "__main__":
    unittest.main()

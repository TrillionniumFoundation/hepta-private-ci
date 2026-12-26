import unittest

import numpy as np
from outcome import utility
from recursive_value import Law

from priced import (
    Signals,
    acquire,
    best,
    check,
    fit,
    fixed,
    prior,
    route,
    signals,
    sweep,
)


class PricedTest(unittest.TestCase):
    def test_cost(self):
        yes = lambda: True
        no = lambda: False
        for read in [True, False]:
            rule = {"mode": "threshold", "limit": 1.0, "read": read}
            self.assertEqual(
                acquire(rule, True, 0.9, yes), (1 if read else 5, 1 + int(read))
            )
            self.assertEqual(acquire(rule, True, 0.9, no), (5, 1 + int(read)))
            self.assertEqual(acquire(rule, True, 1.0, None), (0, 1))
            self.assertEqual(acquire(rule, False, 0.0, None), (0, 0))
            if not read:
                self.assertEqual(acquire(rule, True, 0.9, None), (5, 1))
            else:
                with self.assertRaises(ValueError):
                    acquire(rule, True, 0.9, lambda: 1)

    def test_lexical(self):
        logits = np.zeros((4, 5, 9))
        allowed = np.ones((4, 9), dtype=bool)
        logits[0, 1, 2] = 0.2
        logits[1, 0, 8] = 0.1
        allowed[2, :8] = False
        logits[3, 1, 4] = 0.4
        allowed[3, 4] = False
        a = signals(logits, allowed)
        self.assertEqual(a.same.tolist(), [False, False, True, True])
        self.assertEqual(a.eligible.tolist(), [True, True, False, True])
        np.testing.assert_array_equal(a.gap, [0, 0.1, 0, 0])
        for k in (0, 1):
            saved = prior(logits[:, 0], allowed)
            logits[:, 1 + k :] += 1
            np.testing.assert_array_equal(prior(logits[:, 0], allowed)[1], saved[1])

    def test_thresholds(self):
        rng = np.random.default_rng(5167)
        for count in [32, 64, 128]:
            law = Law(
                rng.integers(0, 5, count),
                np.arange(count) % 4,
                rng.integers(0, 4, count),
            )
            more = rng.random(count) < 0.8
            sig = Signals(
                more,
                rng.choice([0.0, 0.1, 0.3, 0.4, np.nextafter(0.4, 1), 0.7], count),
                (~more) | (rng.random(count) < 0.4),
            )
            scores = rng.random((count, 5, 4))
            scores[..., 0] = rng.integers(0, 2, (count, 5))
            scores[sig.same, 1, 0] = scores[sig.same, 0, 0]
            u = utility(scores)
            results = fit(law, scores, sig)
            for read in [True, False]:
                for b in range(4):
                    rows = sweep(law, u, sig, b, read)
                    for r in rows:
                        combo = results["choose"].copy()
                        combo[b] = r
                        check(law, u, sig, combo)
                    self.assertEqual(
                        best(rows), results["both" if read else "before"][b]
                    )
            base = fixed(law.b, sig, "all")
            reuse = fixed(law.b, sig, "reuse")
            self.assertTrue((reuse[1] == 1).all())
            self.assertTrue(
                (u[np.arange(count), reuse[0]] >= u[np.arange(count), base[0]]).all()
            )
            for plan in results.values():
                a, bits = route(law.b, sig, plan)
                self.assertTrue((bits[a == 0] <= 1).all())
                self.assertTrue((a[~sig.eligible] == 0).all())


if __name__ == "__main__":
    unittest.main()

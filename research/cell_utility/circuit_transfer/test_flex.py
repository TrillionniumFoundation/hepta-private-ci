import unittest
import numpy as np

from flex_data import INF, VISITED, all_states, target, weights
from flex_routes import actions, direct_decision, rule, run
from flex_study import transitions


class FlexTests(unittest.TestCase):
    def setUp(self):
        gen = np.random.default_rng(499)
        self.x = gen.integers(2, size=(12, 45), dtype=np.uint8)
        self.t = gen.integers(40, 560, (12, 6))
        self.t[self.t > 400] = INF
        self.t[0] = INF
        self.bank = {k: gen.integers(-9000000, 9000000, size=(65, 7)) for k in (1, 2)}
        self.z, self.best = all_states(self.x, self.t)

    def test_no_unseen_influence(self):
        for m in range(63):
            substitute = self.t.copy()
            substitute[:, ~VISITED[m]] = 1
            z, best = all_states(self.x, substitute)
            np.testing.assert_array_equal(z[:, m], self.z[:, m])
            np.testing.assert_array_equal(best[:, m], self.best[:, m])

    def test_all_prefixes(self):
        tables = actions(self.z, self.best < INF, self.bank)
        for i, row in enumerate(self.x):
            for m in range(63):
                seen = {k: self.t[i, k] for k in range(6) if VISITED[m, k]}
                for bias in (-1, 0, 1):
                    got = direct_decision(row, m, seen, self.bank, (1, 2, bias))
                    branch = 2 if self.best[i, m] < INF else 1
                    self.assertEqual(got, tables[branch, bias][i, m])
                    self.assertNotIn(got, seen)

    def test_full_information(self):
        y = target(self.t, self.best)
        states = {(1, 0): y}
        values, mask = run(self.best, states, (1, 1, 0))
        self.assertTrue(values[1].all())
        self.assertEqual(mask[0], 63)
        self.assertTrue((values[2][self.best[:, 63] < INF] == 1).all())

    def test_rule(self):
        order = list(range(6))[::-1]
        _, ok, n = rule(self.t, order, 0)
        self.assertTrue(ok.all())
        self.assertTrue((n == 6).all())
        _, _, n = rule(self.t, order, INF)
        self.assertEqual(n[0], 6)
        for i, r in enumerate(self.t):
            self.assertEqual(n[i], next((j+1 for j, k in enumerate(order) if r[k] < INF), 6))

    def test_stop_mask(self):
        with self.assertRaisesRegex(ValueError, "observations"):
            direct_decision(self.x[0], 0, {0: 44}, self.bank, (1, 2, 0))

    def test_bounds(self):
        bad = np.ones((65, 72), dtype=np.int64)
        with self.assertRaisesRegex(ValueError, "moments"):
            weights(bad)

    def test_edges(self):
        scores = {str(m): dict(net=-m) for m in range(1, 16)}
        cal = {str(m): dict(net=m, policy=[1, 2, 0]) for m in range(1, 16)}
        changes = transitions(scores, cal)
        self.assertEqual(changes["regressions"], 28)
        self.assertEqual(changes["orders_with_regression"], 24)
        self.assertEqual(changes["stale_after_removing"], ["claude", "gpt"])


if __name__ == "__main__":
    unittest.main()

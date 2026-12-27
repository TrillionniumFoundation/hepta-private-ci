from itertools import product
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scale import MASK, allocate, build, fit, costs, start, run_arm


class InventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.fn = build(cls.temp.name)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_exact_against_enumeration(self):
        rng = np.random.default_rng(3821)
        for n, counts in [(2, [1]*4), (4, [2]*4), (4, [2, 3, 2, 2])]:
            combos = np.array(list(product(range(1, 15), repeat=n)))
            legal = combos[(MASK[combos].sum(1) == counts).all(1)]
            x = rng.integers(0, 12, size=(10*n, 16))
            for active in (True, False):
                must = np.zeros((10, n), dtype=np.int32)
                if active:
                    mask = legal[rng.integers(len(legal), size=10)]
                    must = mask & -mask
                out = allocate(self.fn, n, counts, x, must.ravel()).reshape(-1, n)
                for k, solution in enumerate(out):
                    feasible = legal[((legal & must[k]) == must[k]).all(1)]
                    value = x[k*n + np.arange(n), feasible].sum(1)
                    np.testing.assert_array_equal(solution, feasible[value.argmin()])

    def test_pool_equivalent_on_separable_instance(self):
        from pool import allocate_pool
        rng = np.random.default_rng(19)
        x = 150. + rng.integers(-32, 32, size=(8, 4)) @ MASK.T
        exact = allocate(self.fn, 8, [4]*4, x)
        pooled, _ = allocate_pool(x)
        self.assertEqual(x[np.arange(8), exact].sum(), x[np.arange(8), pooled].sum())

    def test_infeasible(self):
        x = np.zeros((2, 16))
        with self.assertRaises(ValueError):
            allocate(self.fn, 2, [1]*4, x, [1, 1])
        with self.assertRaises(ValueError):
            allocate(self.fn, 2, [0]*4, x)
        with self.assertRaises(ValueError):
            allocate(self.fn, 2, [3]*4, x)

    def test_monotonic_model_need_not_improve_truth(self):
        # Each job is charged per channel. The pooled model follows optimistic
        # text scores on jobs 0,1. Detailed text actually repairs only job 2.
        menus = np.zeros((4, 16))
        menus[:, MASK[:, 0]] = np.array([[-4], [-3], [-2], [-1]])
        small = allocate(self.fn, 2, [1]*4, menus)
        large = allocate(self.fn, 4, [2]*4, menus)
        self.assertLess(menus[np.arange(4), large].sum(), menus[np.arange(4), small].sum())
        self.assertTrue(MASK[small[2], 0])
        self.assertFalse(MASK[large[2], 0])

    def test_paid_feedback(self):
        rng = np.random.default_rng(71)
        model = fit(rng.normal(size=(4096, 2, 4, 4)), rng.integers(4, size=(4096, 4)))
        x = rng.normal(size=(64, 2, 4, 4))
        state = start(model, x[:, 0])
        pre = allocate(self.fn, 8, [4]*4, costs(*state[:2]))
        seen = np.zeros((len(x), 4), int)

        def observe(rows, k):
            seen[rows, k] += 1
            return x[rows, 1, k]

        actual, pred, _ = run_arm(self.fn, model, x[:, 0], state, pre,
                                  8, [4]*4, observe, True)
        np.testing.assert_array_equal(seen, MASK[actual])
        np.testing.assert_array_equal(pred, np.where(seen[..., None], x[:, 1], x[:, 0]).argmax(-1))


if __name__ == "__main__":
    unittest.main()

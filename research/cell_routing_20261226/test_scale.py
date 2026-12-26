import unittest
import numpy as np

from compact import D
from scale import ALL, N, REPEATS, fit_batch, masks, pairs, process, schedules


class Scale(unittest.TestCase):
    def test_schedules(self):
        orders = schedules(0)
        nodes, paths = masks(orders)
        self.assertEqual(len(paths), REPEATS)
        for i,j in pairs():
            self.assertIn((1 << i) | (1 << j), nodes)
        for owner in range(N):
            self.assertIn(ALL ^ (1 << owner), nodes)
        values = {s:np.array([s.bit_count()]+[0]*11) for s in nodes}
        r, _ = process(nodes, paths, orders, values)
        self.assertEqual(r["order_sum"], [REPEATS]*N)
        self.assertEqual(r["last"], [1]*N)
        self.assertEqual(r["pair_interaction"]["zero"], 435)
        self.assertEqual(r["path_decreases"], 0)

    def test_normalization(self):
        local = np.zeros((N, D, D+1), dtype=np.int64)
        sizes = np.arange(N)+1
        local[:, 0, 0] = sizes
        local[:, 0, -1] = sizes * ((-1)**np.arange(N))
        x = fit_batch([0, 1, 2, 3], local, sizes, False)
        y = fit_batch([0, 1, 2, 3], local, sizes, True)
        self.assertTrue(np.array_equal(x[:3], y[:3]))
        self.assertLess(x[3, 0], 0)
        self.assertEqual(y[3, 0], 0)

    def test_empty_permutation(self):
        with self.assertRaises(ValueError):
            masks([[0]*N])


if __name__ == "__main__":
    unittest.main()

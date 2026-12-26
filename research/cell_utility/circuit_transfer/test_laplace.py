from itertools import combinations
import unittest

import numpy as np

from laplace import D, Local, PAIRS, allowed, coupled, describe, q24, rank


def small():
    rng = np.random.default_rng(1001)
    data = {}
    for i in range(4):
        x = rng.integers(2, size=(10+i, D))
        x[:, -1] = 1
        y = np.eye(3, dtype=np.int64)[rng.integers(3, size=len(x))]
        data[i] = (x, y)
    return data, {i: (x.T@x, x.T@y) for i, (x, y) in data.items()}


class TestGraph(unittest.TestCase):
    def test_domains(self):
        for n in range(1, 5):
            for owners in combinations(range(4), n):
                options = allowed(owners)
                self.assertEqual(len(set(options)), 2**(n*(n-1)//2))
                for code in options:
                    pairs, deg = describe(code, owners)
                    self.assertEqual(sum(deg), 2*len(pairs))
        self.assertEqual(set(allowed((0, 1, 2, 3))), set(range(64)))

    def test_against_stacked_lstsq(self):
        data, raw = small()
        for order in ((0, 1, 2, 3), (0, 2, 3)):
            for code in allowed(order)[::5]:
                weight = 16 if code else 0
                w, obj, _ = coupled({i: raw[i] for i in order}, code, weight)
                cols = np.eye(len(order)*D).reshape(len(order), D, -1)
                design, labels = [], []
                for r, i in enumerate(order):
                    x, y = data[i]
                    design.extend((x@cols[r], 2*cols[r]))
                    labels.extend((y, np.zeros((D, 3))))
                for i, j in describe(code, order)[0]:
                    design.append(np.sqrt(weight)*(cols[order.index(i)]-cols[order.index(j)]))
                    labels.append(np.zeros((D, 3)))
                a, b = np.vstack(design), np.vstack(labels)
                ref = np.linalg.lstsq(a, b, rcond=None)[0]
                np.testing.assert_allclose(w.reshape(-1, 3), ref, atol=1e-10)
                self.assertAlmostEqual(np.square(a@ref-b).sum(), obj)

    def test_empty_disconnected_and_invalid(self):
        _, data = small()
        data[3] = (np.zeros((D, D), np.int64), np.zeros((D, 3), np.int64))
        w = coupled(data, 1, 4)[0]
        self.assertFalse(w[-1].any())
        self.assertTrue(coupled(data, 63, 4)[0][-1].any())
        with self.assertRaises(ValueError):
            coupled(data, 63, 0)
        with self.assertRaises(ValueError):
            coupled({1: data[1]}, 1, 4)
        with self.assertRaises(ValueError):
            q24(np.array([np.inf]))
        data[0][0][1, 2] += 1
        with self.assertRaises(ValueError):
            Local.from_raw(data[0])

    def test_equal_rate_prefers_fewer_edges(self):
        values = {(0, 0): 1, (3, 16): 1, (2, 4): 1}
        self.assertEqual(max(values, key=lambda k: rank(k, values)), (0, 0))

import struct
import unittest

import numpy as np

from probe_worker import ask, compact, expand
from probe_trial import learn
from teachers import Sums, prefix


class Probe(unittest.TestCase):
    def test_layout(self):
        for row in [[15], [3, 15], [15, 0, 9], list(range(16))]:
            self.assertEqual(expand(compact(row), len(row), 16), row)
        with self.assertRaises(ValueError):
            expand(compact([1, 2]), 1, 16)
        with self.assertRaises(ValueError):
            expand(compact([14]), 1, 14)
        with self.assertRaises(ValueError):
            compact([-1])

    def test_first_tie_and_sentinel(self):
        obs = struct.pack("<Q", 0)
        raw = obs+b"\x04"+obs+b"\x02"
        self.assertEqual(expand(ask(raw, obs, 14), 1, 14), [2])
        with self.assertRaises(ValueError):
            ask(obs+b"\x0e", obs, 14)

    def setUp(self):
        self.x = np.zeros((4, 65), dtype=np.int64)
        self.x[:, -1] = 1
        self.x[1, 0] = self.x[2, 1] = self.x[3, 2] = 1
        self.y = np.eye(3, dtype=np.int64)[[0, 1, 1, 2]]
        self.s = Sums(frozenset(range(4)), self.x.T@self.x, self.x.T@self.y)
        self.z = self.x[1:]
        self.u, self.a, self.b = np.array([1, 1, 2]), np.array([1, 0, 0]), np.array([2, 0, 1])

    def test_expanded_rows_and_scaling(self):
        models = learn(self.s, self.z, self.u, self.a, self.b)
        for key, votes in dict(reference=[], self=[self.u]*2, two=[self.a,self.b],
                               agree=[np.array([1,0,2])]*2, first=[self.a], second=[self.b]).items():
            x = np.vstack([self.x]*2+[self.z]*len(votes)+[np.sqrt(8)*np.eye(65)])
            y = np.vstack([self.y]*2+[np.eye(3)[v] for v in votes]+[np.zeros((65,3))])
            direct = np.linalg.lstsq(x, y, rcond=None)[0]
            np.testing.assert_array_equal(models[key], np.rint(direct*prefix.Q))

    def test_removal(self):
        old = learn(self.s, self.z, self.u, self.a, self.b)
        new = learn(self.s, self.z, self.u, self.a, self.u)
        self.assertFalse(np.array_equal(old["two"], new["two"]))
        for k in ("reference", "first", "self"):
            np.testing.assert_array_equal(old[k], new[k])
        with self.assertRaises(ValueError):
            learn(self.s, self.z[[1,1,2]], self.u, self.a, self.b)


if __name__ == "__main__":
    unittest.main()

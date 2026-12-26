import unittest

import backward
import numpy as np
from portfolio import IV, Set, endpoints

import confirm
import freeze


class Procedures(unittest.TestCase):
    def test_moments(self):
        g = np.random.default_rng(47)
        q = g.random((85, 3, 4))
        m = endpoints(q)
        data = Set(g.normal(size=(85, 3, 26)), m[:, [0]] - m, np.arange(85) % 12 + 1)
        law = backward.learn(data)
        p, a = confirm.choose(law, data.x, IV)
        r, met = confirm.outcome(q, m, p)
        self.assertEqual(met.shape, (85, 5, 6))
        np.testing.assert_array_equal(r[:, 1], m[:, IV])
        changed = data.x.copy()
        changed[a != 1, 1] = 9999
        changed[a != 2, 2] = -9999
        new, first = confirm.choose(law, changed, IV)
        np.testing.assert_array_equal(first, a)
        np.testing.assert_array_equal(new[:, 3], p[:, 3])
        np.testing.assert_array_equal(new[a == 0], p[a == 0])
        with self.assertRaises(ValueError):
            confirm.choose(law, data.x, 113)
        before = freeze.model_hash(law)
        law.one[1].weights[0, 0] += 1
        self.assertNotEqual(freeze.model_hash(law), before)


if __name__ == "__main__":
    unittest.main()

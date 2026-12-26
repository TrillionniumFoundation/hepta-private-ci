import unittest

import backward
import numpy as np
from portfolio import MASK, Set, endpoints

import decompose


class Mechanism(unittest.TestCase):
    def test_partition(self):
        rnd = np.random.default_rng(189)
        v = rnd.random((500, 10))
        parts = decompose.components(v)
        np.testing.assert_allclose(
            parts["allocation"] + parts["purchase"], parts["total"], rtol=0, atol=1e-15
        )

    def test_counterfactual(self):
        rnd = np.random.default_rng(366)
        n = 120
        q = rnd.random((n, 3, 4))
        m = endpoints(q)
        data = Set(rnd.normal(size=(n, 3, 26)), m[:, [0]] - m, np.arange(n) % 12 + 1)
        law = backward.learn(data)
        draws, decisions, _ = decompose.pieces(law, data, m)
        c, f, cc, cf, fc, ff, _ = decisions.T
        np.testing.assert_array_equal(c, MASK[cc])
        np.testing.assert_array_equal(c, MASK[cf] & c)
        np.testing.assert_array_equal(f, MASK[fc])
        np.testing.assert_array_equal(f, MASK[ff] & f)
        self.assertTrue(np.all(draws[:, -1] <= draws[:, 7]))
        # Root commitment cannot change even under a new pair of paid observations.
        x = data.x.copy()
        x[:, 1:] *= -5
        np.testing.assert_array_equal(decompose.switch(law, x, f, False), fc)


if __name__ == "__main__":
    unittest.main()

"""Independent enumeration of the directed perfect matching moments."""
from itertools import permutations
import unittest
from test_quartet import fixture
import stability as s
from stability import np


class Exact(unittest.TestCase):
    def test_ordered_covariance(self):
        rng = np.random.default_rng(8239)
        for n in (4, 6):
            data = rng.normal(size=(n, n, 4))
            data[np.arange(n), np.arange(n)] = 0.
            mu, cov = s.exact_moments(data)
            all_orders = np.array(list(permutations(range(n)))).reshape(-1, n//2, 2)
            estimates = data[all_orders[:, :, 0], all_orders[:, :, 1]].mean(1)
            np.testing.assert_allclose(mu, estimates.mean(0), atol=1.e-12)
            np.testing.assert_allclose(cov, np.cov(estimates.T, bias=True), atol=1.e-12)
        with self.assertRaises(ValueError):
            s.exact_moments(np.zeros((5, 5, 2)))

    def test_aligned_sample(self):
        tr, dev, p, prep = fixture()
        a, _ = s.p.fit(p, prep, tr, dev)
        b, stats = s.j.fit(p, prep, tr, dev)
        s.j.select_global({"test": b}, {"test": stats})
        rng = np.random.default_rng(587)
        a["mid"]["w"] = b["mid"]["w"] = rng.normal(size=(178, 16))
        a["late"]["w"] = rng.normal(size=(56, 20))
        b["joint"]["w"] = rng.normal(size=(560, 51))
        b["level"] = .8
        idx = s.j.ordered(dev[0])
        d = s.offline(p, prep, a, b, dev, idx)
        table, _ = s.m.replay(p, prep, a, dev)
        revised, _ = s.m.replay(p, prep, b, dev)
        stat = s.aggregate(dev, d, idx, dict(actor_moments=np.c_[table[:, :3], revised[:, 1:3]]))
        self.assertLess(stat["max_replay_error"], 1.e-12)
        self.assertEqual(stat["ordered_pairs"], 180)


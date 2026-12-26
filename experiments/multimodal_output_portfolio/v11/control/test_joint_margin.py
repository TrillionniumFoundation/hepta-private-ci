"""Exploratory controller tests, independent of the media cache."""
import unittest
import joint_margin as j
from test_quartet import fixture
from quartet import np


class Joint(unittest.TestCase):
    def test_all_menus(self):
        rng = np.random.default_rng(9329)
        n = len(j.p.GROUPS)
        groups = np.arange(n)
        action = j.p.GROUPS[groups, 1:].ravel()
        active = np.flatnonzero(action)
        x = rng.normal(size=(2*n, 217))
        z = rng.normal(size=(len(active), 217))
        saved = rng.normal(size=(2*n, 16))

        def model(num, size):
            return dict(mu=rng.normal(size=num), sd=rng.uniform(.2, .8, num),
                        w=rng.normal(size=(num, size)), b=rng.normal(size=size))

        policy = dict(level=.6, joint=model(560, 51), late=model(56, 20))
        mac = np.zeros(2*n, int)
        recommendations = j.recommend(policy, saved, groups, action, active, x, z, mac)
        np.testing.assert_array_equal(mac, 280 * (action > 0))
        # Evaluate all margins, then fetch the one for each menu.
        data = np.zeros((2*n, 280))
        data[active] = j.augment(x[active], z)
        pred = j.ridge_predict(data.reshape(n, 560), policy["joint"])
        for k, (a, b) in enumerate(j.p.MENUS):
            if a == b:
                self.assertEqual(recommendations[k], a)
                continue
            m = np.c_[np.zeros(2), saved[2*k:2*k+2]]
            def value(q):
                l, r = j.p.ROUTES[q]
                return m[0, l] + m[1, r]
            val = .4 * (value(a) - value(b)) + .6 * pred[k, j.INDEX[k]]
            self.assertEqual(recommendations[k], a if val >= 0 else b)

    def test_zero_and_full_feedback(self):
        tr, dev, p, prep = fixture()
        policy, stats = j.fit(p, prep, tr, dev)
        j.select_global({"k": policy}, {"k": stats})
        rng = np.random.default_rng(812)
        policy["mid"]["w"] = rng.normal(size=(178, 16))
        policy["joint"]["w"] = rng.normal(size=(560, 51))
        policy["level"], policy["blend"] = 0., 0.
        a, r = j.m.replay(p, prep, policy, tr)
        np.testing.assert_array_equal(a[:, 0], a[:, 2])
        self.assertEqual(r["counts"]["late_requests_B_A"], 0)
        policy["level"] = 1.
        _, s = j.m.replay(p, prep, policy, tr)
        self.assertEqual(r["mac"], s["mac"])
        self.assertGreater(s["counts"]["late_requests_B_A"], 0)
        self.assertLess(s["max_error"], 1.e-12)


if __name__ == "__main__":
    unittest.main()

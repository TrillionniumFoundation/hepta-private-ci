"""Ground truth by independent sparse enumeration and cost accounting."""
from unittest.mock import patch
import unittest
import run_eight as r
from run_eight import e, p, A, B, np, g
from test_quartet import fixture


def enumerate_exact(n, residual):
    if n == 0:
        if residual == 0:
            yield ()
        return
    for route, cost in enumerate(p.COST - p.START):
        if residual >= cost:
            for other in enumerate_exact(n-1, residual-cost):
                yield (route,) + other


class ExactOctet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = e.compile_solver()
        cls.engine = cls.lib.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.lib.__exit__(None, None, None)

    def test_full_history(self):
        rng = np.random.default_rng(1091)
        delta = np.array([0, 2*2008 + 32*12, 3*2008 + 32*112,
                          4*2008 + 32*116, 5*2008 + 32*24])
        costs = delta + 8*p.START
        scores = rng.normal(size=(len(costs), 8, 17))
        shocks = rng.normal(size=(2, 48, 8, 17))
        shocks -= shocks.mean(1, keepdims=True)
        locked, initial, value, stats = e.solve(self.engine, scores, costs, shocks)
        np.testing.assert_allclose(value[:, 0], e.convolution(scores, costs), rtol=0., atol=1.e-12)
        for k in range(len(costs)):
            routes = np.array(list(enumerate_exact(8, delta[k])))
            self.assertEqual(stats[k, 0], len(routes))
            heads, group = np.unique(A[routes], axis=0, return_inverse=True)
            self.assertEqual(len(heads), stats[k, 2])
            early = scores[k, np.arange(8), routes].sum(1)
            np.testing.assert_array_equal(locked[k], routes[early.argmax()])
            assert abs(early.max() - value[k, 0]) < 1.e-12
            choices = []
            for j in range(len(heads)):
                menu = routes[group.ravel() == j]
                late = (scores[k] + shocks[0])[:, np.arange(8), menu].sum(2)
                truth = (scores[k] + shocks[1])[:, np.arange(8), menu].sum(2)
                choices.append(truth[np.arange(48), late.argmax(1)].mean())
            np.testing.assert_array_equal(initial[k], heads[np.argmax(choices)])
            self.assertAlmostEqual(max(choices), value[k, 1], places=11)

    def test_unrestricted_late(self):
        rng = np.random.default_rng(416)
        paths = rng.integers(17, size=(10, 8))
        price = p.COST[paths].sum(1)
        scores = rng.normal(size=(len(paths), 8, 5))
        actual = e.complete(price, A[paths], scores)
        for t, row in enumerate(paths):
            # Individual first actions fixed. Independently enumerate all choices.
            import itertools
            options = [np.flatnonzero(A == first) for first in A[row]]
            candidates = np.array(list(itertools.product(*options)))
            same = candidates[p.COST[candidates].sum(1) == price[t]]
            objective = scores[t, np.arange(8), B[same]].sum(1)
            np.testing.assert_array_equal(actual[t], same[objective.argmax()])

    def test_delivery(self):
        tr, dev, net, prep = fixture()
        mid = p.sample(net, prep, tr)
        check = p.sample(net, prep, dev)
        rng = np.random.default_rng(147)
        policy = dict(mid=p.select(mid, check, False)[0], late=p.select(mid, check, True)[0],
                      shocks=rng.normal(size=(2, 48, 8, 17)))
        policy["mid"]["w"] = rng.normal(0., .01, size=(178, 16))
        policy["late"]["w"] = rng.normal(0., .01, size=(56, 20))
        args = np.array(dev[1])[:16], dev[3][:16, :20], dev[4][:16, :5]
        words, audio, video = args
        original = g.raw
        counts = np.zeros(4, int)
        def trace(*args):
            counts[args[-1]] += len(args[2])
            return original(*args)
        alt = words, audio.copy(), video.copy()
        alt[1][:, 12:] = 0.
        alt[2][:, 3:] = 1.
        wanted = np.zeros(4, int)
        with patch.object(g, "raw", trace):
            info = e.prepare(self.engine, net, prep, policy, words, audio[:, :12], video[:, :3])
            for arm in r.ARMS[:-1]:
                _, selected, mac, _ = e.deliver(net, prep, policy, info, arm, *args,
                                                cached=info.pop("cached", None))
                np.testing.assert_array_equal(mac.reshape(-1, 8).sum(1), info["price"])
                for j in range(4):
                    wanted[j] += len(words) + np.sum(A[selected] == j+1) + np.sum(B[selected] == j+1)
        np.testing.assert_array_equal(wanted, counts)
        for arm in r.ARMS[:-1]:
            _, before, _, _ = e.deliver(net, prep, policy, info, arm, *args)
            _, after, _, _ = e.deliver(net, prep, policy, info, arm, *alt)
            np.testing.assert_array_equal(A[before], A[after])
            if arm in ("A", "Q", "F"):
                np.testing.assert_array_equal(before, after)


if __name__ == "__main__":
    unittest.main()

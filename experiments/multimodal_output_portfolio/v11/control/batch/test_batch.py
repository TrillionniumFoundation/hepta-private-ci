"""Independent exact checks, before any access to the CREMA-D cache."""
import unittest
from unittest.mock import patch

import allocation as s
import run_batch as r
from allocation import np, A, B, WIDTH, g
from test_quartet import fixture


class FiniteMenus(unittest.TestCase):
    def test_all_reachable_prices(self):
        rng = np.random.default_rng(36430)
        scores = rng.normal(size=(len(s.FOUR_COSTS), 4, 17))
        scores[:, :, 0] = 0.
        for maximize in (True, False):
            split = s.convolution(scores, s.FOUR_COSTS, maximize)
            for index, cost in enumerate(s.FOUR_COSTS):
                paths = s.ALL[s.ALL_COST == cost]
                values = scores[index, np.arange(4), paths].sum(1)
                expected = values.max() if maximize else values.min()
                self.assertAlmostEqual(expected, split[index], places=12)

    def test_empirical_optimum(self):
        rng = np.random.default_rng(20261214)
        n = 18
        scores = rng.normal(size=(n, 4, 17))
        scores[:, :, 0] = 0.
        signal = rng.normal(size=(6, 4, 17))
        truth = rng.normal(size=signal.shape)
        signal -= signal.mean(0)
        truth -= truth.mean(0)
        fixed, cost, exact, groups = s.plan(scores, (signal, truth), [0., .5, 1.])
        seen = False
        for t in range(n):
            market = s.MARKET[cost[t]]
            rows = s.ALL[s.ALL_COST == cost[t]]
            now = scores[t, np.arange(4), rows].sum(1)
            np.testing.assert_array_equal(rows[now.argmax()], exact[t])
            self.assertLessEqual(scores[t, np.arange(4), fixed[t]].sum(), now.max() + 1.e-12)
            current, future = [], []
            for first in market.first:
                paths = rows[(A[rows] == first).all(1)]
                current.append(scores[t, np.arange(4), paths].sum(1).max())
                outcomes = []
                for news, realized in zip(signal, truth):
                    utilities = (scores[t] + news)[np.arange(4), paths].sum(1)
                    choice = paths[utilities.argmax()]
                    outcomes.append((scores[t] + realized)[np.arange(4), choice].sum())
                future.append(np.mean(outcomes))
            for i, alpha in enumerate((0., .5, 1.)):
                expected = (1. - alpha) * np.array(current) + alpha * np.array(future)
                self.assertAlmostEqual(expected[groups[t, i]], expected.max(), places=12)
            seen |= groups[t, 0] != groups[t, 2]
        self.assertTrue(seen)

    def test_imperfect_future_rule(self):
        # Two equiprobable centered scenarios. Perfectly anti-correlated rewards
        # make acting on a future signal harmful despite its apparent spread.
        market = s.MARKET[314592]
        pick = np.flatnonzero((market.members >= 0).sum(1) >= 2)[0]
        route = market.paths[market.members[pick, 0]]
        news = np.zeros((2, 4, 17))
        news[0, np.arange(4), route] = 1.
        news[1] = -news[0]
        now = np.zeros((1, len(market.paths)))
        positive = s.continuation(market, now, news, news)
        negative = s.continuation(market, now, news, -news)
        self.assertGreater(positive[0, pick], 0.)
        np.testing.assert_array_equal(positive, -negative)

    def test_zero_shocks(self):
        rng = np.random.default_rng(133)
        scores = rng.normal(size=(24, 4, 17))
        zero = np.zeros((4, 4, 17))
        _, costs, fixed, decisions = s.plan(scores, (zero, zero), [0., 1.])
        for row in decisions.T:
            np.testing.assert_array_equal(s.firsts(costs, row), A[fixed])


class Service(unittest.TestCase):
    def test_mask_counts_and_price(self):
        tr, dev, net, prep = fixture()
        policy, _ = s.fit(net, prep, tr, dev)
        rng = np.random.default_rng(77331)
        policy["mid"]["w"] = rng.normal(0., .01, (178, 16))
        policy["late"]["w"] = rng.normal(0., .01, (56, 20))
        policy["shocks"] = tuple(rng.normal(0., .2, (8, 4, 17)) for _ in range(2))
        words = dev[1]
        audio, video = dev[3][:, :20], dev[4][:, :5]
        alt = audio.copy(), video.copy()
        alt[0][:, 12:] = .1
        alt[1][:, 3:] = .9
        price = None
        for arm in r.ARMS[:-1]:
            calls = np.zeros(4, int)
            raw = g.raw
            def emit(*args):
                calls[args[-1]] += len(args[2])
                return raw(*args)
            with patch.object(g, "raw", emit):
                _, paths, mac, _ = s.deliver(net, prep, policy, arm, words, audio, video)
            for j in range(4):
                expected = len(words) + (A[paths] == j+1).sum() + (B[paths] == j+1).sum()
                self.assertEqual(expected, calls[j])
            active = np.sum(A[paths] > 0)
            execution = len(words) * (2*54*32 + 178*16) + active * (54*32 + 56*5)
            execution += int(calls @ (32 * np.array(WIDTH)))
            self.assertEqual(execution, mac.sum())
            if price is None:
                price = mac.reshape(-1, 4).sum(1)
            np.testing.assert_array_equal(price, mac.reshape(-1, 4).sum(1))
            _, new, _, _ = s.deliver(net, prep, policy, arm, words, *alt)
            np.testing.assert_array_equal(A[paths], A[new])
            if arm in ("A", "F"):
                np.testing.assert_array_equal(paths, new)
        _, report = r.replay(net, prep, policy, dev)
        self.assertLess(report["max_output_error"], 1.e-12)
        self.assertLess(report["max_frontier_error"], 1.e-12)
        self.assertGreater(report["counts"]["H_G_groups"], 0)


if __name__ == "__main__":
    unittest.main()

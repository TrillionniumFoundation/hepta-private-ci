import unittest
from unittest.mock import patch

from test_quartet import fixture
import pair_value as v
import pair_measure as m
from quartet import np, A, B, g


class Enumeration(unittest.TestCase):
    def test_reference(self):
        # No use of production grouping inside the independent enumeration.
        by_cost = {}
        for i in range(17):
            for j in range(17):
                price = int(v.COST[i] + v.COST[j])
                if price <= v.LIMIT:
                    by_cost.setdefault(price, {}).setdefault((A[i], A[j]), []).append((i, j))
        self.assertEqual(len(by_cost), 39)
        self.assertEqual(sum(map(len, by_cost.values())), 116)
        self.assertEqual(sum(len(d) > 1 and max(map(len, d.values())) == 2
                             for d in by_cost.values()), 16)
        for k, (bucket, a, b) in enumerate(v.GROUPS):
            expected = by_cost[v.PRICES[bucket]][a, b]
            self.assertEqual(set(expected), set(map(tuple, v.ROUTES[v.MENUS[k]])))
            self.assertEqual(len(expected), v.COUNTS[k])
            self.assertEqual(len({(B[i], B[j]) for i, j in expected}), len(expected))

    def test_exhaustive_first_and_last(self):
        rng = np.random.default_rng(177)
        n = len(v.ROUTES)
        early = rng.normal(0., .01, size=(n, 2, 17))
        # Give every legal route a turn as winner, including all 39 prices.
        early[np.arange(n)[:, None], np.arange(2), v.ROUTES] += 1.
        late = rng.normal(size=(n, 2, 5))
        cuts = np.sort(rng.uniform(0., 2., (116, v.BINS - 1)), axis=1)
        corr = rng.normal(size=(116, v.BINS))
        corr[v.COUNTS == 1] = 0.
        base, groups = v.first(early, dict(cuts=cuts, correction=corr), [0., 1.])
        np.testing.assert_array_equal(base, np.arange(n))
        np.testing.assert_array_equal(groups[:, 0], v.GROUP)
        post = v.late_choices(groups[:, 1], late)
        for r in range(n):
            scores = {}
            for group in v.AVAILABLE[v.BUCKET[r]]:
                menu = np.flatnonzero(v.GROUP == group)
                values = [early[r, 0, i] + early[r, 1, j] for i, j in v.ROUTES[menu]]
                spread = max(values) - min(values)
                scores[group] = max(values) + corr[group, sum(cuts[group] <= spread)]
            winner = max(scores, key=scores.get)
            self.assertEqual(groups[r, 1], winner)
            menu = np.flatnonzero(v.GROUP == winner)
            values = [late[r, 0, B[i]] + late[r, 1, B[j]] for i, j in v.ROUTES[menu]]
            self.assertEqual(post[r], menu[np.argmax(values)])

    def test_signed_correction(self):
        rng = np.random.default_rng(581)
        truth = rng.normal(size=(80, 2, 17))
        w = np.ones(len(truth)) / len(truth)
        positive = v.calibrator(-truth, truth, truth, w)["correction"]
        negative = v.calibrator(truth, -truth, truth, w)["correction"]
        np.testing.assert_allclose(positive, -negative)
        self.assertTrue(np.all(positive[v.RECOURSE] > 0))
        self.assertTrue(np.all(positive[v.COUNTS == 1] == 0))


class Delivery(unittest.TestCase):
    def test_pair(self):
        tr, dev, p, prep = fixture()
        policy, _ = v.fit(p, prep, tr, dev)
        policy["blend"] = .5
        rng = np.random.default_rng(52)
        policy["mid"]["w"] = rng.normal(0., .01, (178, 16))
        policy["late"]["w"] = rng.normal(0., .01, (56, 20))
        policy["table"]["correction"][v.RECOURSE] = .5
        words, sound, video = dev[1], dev[3][:, :20], dev[4][:, :5]
        unseen = sound.copy(), video.copy()
        unseen[0][:, 12:] = 0.
        unseen[1][:, 3:] = 0.
        for arm in m.ARMS[:-1]:
            seen = []
            raw = g.raw

            def check(*args):
                seen.append((args[-1], len(args[2])))
                return raw(*args)

            with patch.object(g, "raw", check):
                _, c, counts = v.deliver(p, prep, policy, arm, words, sound, video)
            planned = v.ROUTES[c].ravel()
            for head in range(4):
                expected = (len(words) + int(np.sum(A[planned] == head + 1)) +
                            int(np.sum(B[planned] == head + 1)))
                self.assertEqual(sum(n for j, n in seen if j == head), expected)
            _, alt, _ = v.deliver(p, prep, policy, arm, words, *unseen)
            np.testing.assert_array_equal(v.GROUP[c], v.GROUP[alt])
            np.testing.assert_array_equal(counts, v.COST[planned])
            if arm == "A":
                np.testing.assert_array_equal(c, alt)
        _, report = m.replay(p, prep, policy, tr)
        self.assertGreater(report["counts"]["exposed"], 0)
        self.assertGreater(report["counts"]["first_pairs_C_B"], 0)
        self.assertLess(report["max_error"], 1.e-12)


if __name__ == "__main__":
    unittest.main()

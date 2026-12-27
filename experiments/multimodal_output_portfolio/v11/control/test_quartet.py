import itertools
import unittest
from unittest.mock import patch

import quartet as q
import fit
import measure
import control
from test_network import example
from quartet import np


def fixture():
    train = example(72)
    dev = example(36)
    train[0][:] //= 6
    dev[0][:] = 48 + dev[0] // 6
    _, x, y = q.g.packet(train)
    return train, dev, control.start(1343), control.prepare(x, y)


class Solver(unittest.TestCase):
    def test_quartets(self):
        people = np.repeat(np.arange(4), [8, 22, 23, 24])
        for seed in q.SEEDS:
            stream = q.stream(people, seed)
            self.assertTrue(np.all(people[stream] == people[stream[:, 0], None]))
            self.assertTrue(np.all(np.diff(np.sort(stream, axis=1), axis=1) > 0))
            counts = np.bincount(stream.ravel())
            for i in np.unique(people):
                self.assertEqual(len(np.unique(counts[people == i])), 1)

    def test_exact_and_deferred(self):
        rng = np.random.default_rng(71)
        n = 100
        tables = rng.normal(size=(n, 4, 4))
        prices = fit.contrasts(tables.reshape(-1, 4)).reshape(n, 4, 3)
        fixed, _ = q.middle_values(prices, np.zeros((n, 6, 2)), 1.)
        actual = q.allocate(fixed.argmin(1), prices[:, :, :2])
        costs = np.take_along_axis(tables, actual[:, :, None], axis=2).sum(1).ravel()
        oracle = np.min([tables[:, np.arange(4), perm].sum(1)
                         for perm in itertools.permutations(range(4))], axis=0)
        np.testing.assert_allclose(costs, oracle)

        # A two-scenario oracle continuation is an independent Bellman check.
        other = rng.normal(size=tables.shape)
        f = .5 * (tables + other)
        expected = fit.contrasts(f.reshape(-1, 4)).reshape(n, 4, 3)
        future = []
        optima = []
        for table in (tables, other):
            d = fit.contrasts(table.reshape(-1, 4)).reshape(n, 4, 3)
            future.append(.5 * abs(d[:, q.PAIRS[:, 0], :2] - d[:, q.PAIRS[:, 1], :2]))
            best = []
            for edge in range(6):
                options = []
                for l, r in itertools.product((0, 1), repeat=2):
                    perm = np.empty(4, dtype=int)
                    perm[q.PAIRS[edge]] = [l, 1-l]
                    perm[q.PAIRS[5-edge]] = [2+r, 3-r]
                    options.append(table[:, np.arange(4), perm].sum(1))
                best.append(np.min(options, axis=0))
            optima.append(np.stack(best, axis=1))
        _, dynamic = q.middle_values(expected, np.mean(future, axis=0), 1.)
        np.testing.assert_array_equal(dynamic.argmin(1), np.mean(optima, axis=0).argmin(1))

    def test_center_equivalence(self):
        rng = np.random.default_rng(983)
        x = rng.normal(size=(18, 3))
        people = np.repeat(np.arange(3), [4, 5, 9])
        within = fit.center(x, people)
        for a in np.unique(people):
            y = x[people == a]
            gaps = [y[i] - y[j] for i, j in itertools.combinations(range(len(y)), 2)]
            np.testing.assert_allclose(np.sum(np.square(gaps), axis=0) / len(y)**2,
                                       np.mean(within[people == a]**2, axis=0))


class Execution(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train, cls.dev, cls.p, cls.prep = fixture()
        cls.policy, _ = fit.fit(cls.p, cls.prep, cls.train, cls.dev)
        cls.policy["blend"] = .75

    def test_match_cost_score_and_nonanticipation(self):
        actors, words, _, audio, video = self.train
        tables, _ = fit.all_moments(self.p, self.prep, self.train)
        _, _, y = q.g.packet(self.train)
        args = audio[:, :20].copy(), video[:, :5].copy()
        modified = args[0].copy(), args[1].copy()
        modified[0][:, 12:] = 1. - modified[0][:, 12:]
        modified[1][:, 3:] = 1. - modified[1][:, 3:]
        self.assertEqual(q.linear_mac(self.policy), 302528)
        for arm in ("A", "B", "C"):
            def emit(*inputs):
                j = inputs[-1]
                calls[j] += len(inputs[2])
                return raw(*inputs)

            raw = q.g.raw
            calls = np.zeros(4, dtype=int)
            with patch.object(q.g, "raw", emit):
                out, plan, mac = q.deliver(self.p, self.prep, self.policy, arm, words, *args)
            # Initial four heads plus purchase counts (2,1,2,1) per quartet.
            np.testing.assert_array_equal(calls, len(words)//4 * np.array([6,5,6,5]))
            scores = measure.score(self.prep, y, out, plan)
            np.testing.assert_allclose(scores.ravel(), tables[np.arange(len(words)), plan.ravel()],
                                       atol=1.e-12, rtol=0)
            self.assertEqual(mac, len(words)//4 * 302528)
            _, other, _ = q.deliver(self.p, self.prep, self.policy, arm, words, *modified)
            np.testing.assert_array_equal(plan // 2, other // 2)
            if arm == "A":
                np.testing.assert_array_equal(plan, other)
            with self.assertRaises(ValueError):
                q.deliver(self.p, self.prep, self.policy, arm, words, audio, video)

    def test_replay_and_isolation(self):
        actors = self.train[0]
        original = actors.copy()
        matrix, report = measure.replay(self.p, self.prep, self.policy, self.train)
        self.assertLess(report["max_error"], 1.e-12)
        self.assertEqual(matrix.shape, (len(np.unique(actors)), 4))
        np.testing.assert_array_equal(actors, original)
        with self.assertRaises(ValueError):
            fit.fit(self.p, self.prep, self.dev, self.train)


if __name__ == "__main__":
    unittest.main()

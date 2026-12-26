"""Independent enumeration and no-peeking checks for paired output control."""
import unittest
from itertools import product

import numpy as np
from planner import ARMS, MASK, plan, execute, fit, buckets, moment


def brute(model, initial):
    """Recompute every conditional objective without the slope decomposition."""
    opt, preset = np.inf, np.inf
    ix = np.array([buckets(row, model["edge"]) for row in initial])
    coarse = model["coarse"][np.arange(4), ix]
    prob = model["prob"][np.arange(4), ix]
    posterior = model["posterior"][np.arange(4), ix]
    for u, v in ARMS:
        total = 0.
        allowed = [m for m in range(1, 15) if m & (1<<u) and not m & (1<<v)]
        average = np.zeros(4)
        for g, h in product(range(4), repeat=2):
            weight = prob[0, u, g]*prob[1, v, h]
            scores = []
            for m in allowed:
                risk = []
                for job, first, value in [(0, u, g), (1, v, h)]:
                    p = coarse[job].copy()
                    for k in range(4):
                        if int(MASK[m, k]) != job:
                            p[k] = prob[job, k] @ posterior[job, k]
                    p[first] = posterior[job, first, value]
                    risk.append(moment(p, 3.))
                scores.append(sum(risk)/2)
            average += weight*np.array(scores)
            total += weight*min(scores)
        opt, preset = min(opt, total), min(preset, average.min())
    return opt, preset


class TestControl(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(14)
        self.model = fit(rng.normal(size=(400, 2, 4, 4)), rng.integers(4, size=(400, 4)))
        self.initial = rng.normal(size=(5, 2, 4, 4))

    def test_moment(self):
        p = np.array([.7, .5, .3, .1])
        weights = np.prod(np.where(MASK, p, 1-p), axis=1)
        loss = .45*MASK.any(1) + .55*MASK.mean(1)
        self.assertAlmostEqual(moment(p, 3.), weights @ np.exp(3*loss))
        self.assertAlmostEqual(moment(p, 0.), weights @ loss)

    def test_bellman(self):
        row = plan(self.model, self.initial)
        for j in range(len(self.initial)):
            adaptive, preset = brute(self.model, self.initial[j])
            self.assertAlmostEqual(row["price"][j], preset, places=11)
            self.assertAlmostEqual(row["dynamic_price"][j], adaptive, places=11)

    def test_sensor_ledger(self):
        table = plan(self.model, self.initial)
        visited = set()
        def read(ix, job, channel):
            for i in ix:
                self.assertNotIn((i, channel), visited)
                visited.add((i, channel))
            return np.zeros((len(ix), 4))
        execute(self.model, table["dynamic"], read)
        self.assertEqual(len(visited), 4*len(self.initial))

    def test_no_news(self):
        self.model["posterior"][:] = .3
        res = plan(self.model, self.initial)
        np.testing.assert_allclose(res["price"], res["dynamic_price"], atol=1e-12, rtol=0)

    def test_rejection(self):
        table = plan(self.model, self.initial)
        with self.assertRaises(ValueError):
            execute(self.model, table["dynamic"], lambda rows, job, k: np.full((len(rows), 4), np.nan))
        table["dynamic"][1].fill(15)
        with self.assertRaises(ValueError):
            execute(self.model, table["dynamic"], lambda rows, job, k: np.zeros((len(rows), 4)))
        self.initial[0, 0, 0, 0] = np.inf
        with self.assertRaises(ValueError):
            plan(self.model, self.initial)


if __name__ == "__main__":
    unittest.main()

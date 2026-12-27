"""Independent tests of causal execution, joint risk, optimization and shift bounds."""
from functools import lru_cache
import json
from pathlib import Path
import unittest

import numpy as np
from scipy.optimize import minimize

import history as h
import minimax
import study

HERE = Path(__file__).resolve().parent


def direct(tree, law, costs=h.COST):
    """Build a separate observation-history design and minimize its primal moment."""
    index = {}
    paths = []
    bills = []
    for word in range(16):
        path = []
        branch = tree
        bill = 0
        known = ()
        for t in range(4):
            if branch:
                m = branch[0]
                answer = (word >> m) & 1
                known += ((m, answer),)
                bill += costs[m]
                branch = branch[1+answer]
            path.append(index.setdefault((known, t), len(index)))
        paths.append(path)
        bills.append(bill)
    paths = np.asarray(paths)
    targets = np.array([list(map(int, format(i, "04b")[::-1])) for i in range(10)])

    def objective(x):
        diff = x[paths][None]-targets[:, None, :]
        loss = (diff**2).mean(axis=-1)+.008*np.array(bills)
        mass = law*np.exp(2*loss)
        grad = (mass[:, :, None]*diff).sum(0)
        return mass.sum(), np.bincount(paths.ravel(), weights=grad.ravel(), minlength=len(index))

    result = minimize(objective, np.full(len(index), .5), method="L-BFGS-B",
                      jac=True, bounds=[(0., 1.)]*len(index),
                      options={"gtol": 1e-12, "ftol": 1e-15, "maxiter": 500})
    return np.log(result.fun)/2


class HistoryTests(unittest.TestCase):
    def test_count_and_filtration(self):
        @lru_cache(None)
        def count(items, b):
            return 1+sum(count(items[:i]+items[i+1:], b-c)**2
                         for i, c in enumerate(items) if c <= b)
        plans = h.Plans()
        self.assertEqual(len(plans.trees), count(h.COST, h.LIMIT))
        self.assertEqual(len(set(plans.trees)), 849)
        self.assertEqual(plans.fixed.sum(), 29)
        for t, tree in enumerate(plans.trees):
            mapping = {}
            for word in range(16):
                mask = 0
                cost = 0
                path = ()
                branch = tree
                for k in range(4):
                    if branch:
                        sensor = branch[0]
                        self.assertEqual(mask & (1 << sensor), 0)
                        mask |= 1 << sensor
                        cost += h.COST[sensor]
                        bit = (word >> sensor) & 1
                        path += ((sensor, bit),)
                        branch = branch[bit+1]
                    group = plans.groups[t, k, word]
                    self.assertEqual(mapping.setdefault((k, group), path), path)
                self.assertEqual(cost, plans.bills[t, word])
                self.assertLessEqual(cost, h.LIMIT)

    def test_independent_continuous_primal(self):
        p = np.random.default_rng(121).dirichlet(np.full(160, .4)).reshape(10, 16)
        plans = h.Plans()
        results = h.optimize(p, plans)
        for i in (0, 2, 13, 96, 141, 245, 450, 531, 738, 848):
            optimum = direct(plans.trees[i], p)
            self.assertLessEqual(results["lower"][i], optimum+1e-11)
            self.assertLessEqual(optimum, results["upper"][i]+1e-11)

    def test_release_and_read_boundaries(self):
        def fail():
            raise AssertionError("accessed unpaid bit")
        writes = np.arange(64).reshape(4, 16)/64
        tree = (0, (1, (), ()), (2, (), ()))
        readers = (lambda: 1, fail, lambda: 1, fail)
        answer, purchased, spent = h.execute(tree, writes, readers)
        np.testing.assert_array_equal(answer, writes[range(4), [1, 5, 5, 5]])
        self.assertEqual((purchased, spent), ([0, 2], 3))
        with self.assertRaises(ValueError):
            h.execute(tree, writes, (lambda: 1, fail, fail, fail), limit=2)
        with self.assertRaises(ValueError):
            h.execute((0, (0, (), ()), ()), writes, [lambda: 0]*4)
        with self.assertRaises(ValueError):
            h.execute(tree, writes, [lambda: 7]*4)

    def test_posterior_alias_and_minimax(self):
        counter = study.collision()
        self.assertAlmostEqual(counter["full"], .024)
        self.assertGreater(counter["gap_lower"], .03)
        p = np.zeros((10, 16))
        q = np.zeros_like(p)
        p[0, 0] = q[9, 0] = 1.
        # With no signal the robust write is midway between digits 0 and 9.
        plans = h.Plans(limit=0)
        _, action, result = minimax.minimax(p, q, plans, steps=10)
        self.assertAlmostEqual(result["continuous_lower"], .125)
        self.assertAlmostEqual(result["continuous_upper"], .125)
        np.testing.assert_allclose(action[:, 0], [.5, 0., 0., .5])
        mixture, bounds = minimax.randomized(p, q, plans, steps=10)
        self.assertAlmostEqual(bounds["lower"], .125)
        self.assertAlmostEqual(bounds["upper"], .125)
        self.assertAlmostEqual(sum(w for w, *_ in mixture), 1.)

    def test_mixture_by_deployment_replay(self):
        raw = json.loads((HERE/"results.json").read_text())
        mix = json.loads((HERE/"mixture.json").read_text())
        deterministic = json.loads((HERE/"minimax.json").read_text())
        self.assertLess(mix["model"]["upper"], deterministic["model"]["continuous_lower"])
        plans = h.Plans()
        parts = mix["model"]["policies"]
        self.assertAlmostEqual(sum(row["weight"] for row in parts), 1.)
        for level in (0., .075, .15):
            law = study.channel(np.array(raw["counts"]["holdout"]), level)
            recovered = 0.
            for row in parts:
                j = row["idx"]
                table = np.full((4, 16), np.nan)
                for t, g, value in row["payload"]["rows"]:
                    table[t, g] = value
                output = np.column_stack([h.execute(row["payload"]["tree"], table,
                    [(lambda bit=bit: int(bit)) for bit in word])[0] for word in h.BITS])
                risk = h.assess(law, plans, j, output)["risk"]
                recovered += row["weight"]*np.exp(h.ETA*risk)
            self.assertAlmostEqual(np.log(recovered)/h.ETA,
                                   mix["measures"]["holdout"][str(level)]["risk"])

    def test_stored_fit_and_holdout(self):
        raw = json.loads((HERE/"results.json").read_text())
        panels = {k:np.array(v) for k, v in raw["counts"].items()}
        self.assertEqual(int(panels["control"].sum()), 500)
        self.assertEqual(int(panels["holdout"].sum()), 597)
        # Independently integrate the stored policy with scalar enumeration.
        policy = raw["training"]["history"]["payload"]
        values = {(t, key):a for t, key, a in policy["rows"]}
        for env, inversion in (("usual", 0.), ("common_inversion", .15)):
            total = 0.
            for word in range(16):
                path = policy["tree"]
                obs = 0
                outputs = []
                bill = 0
                for t in range(4):
                    if path:
                        m = path[0]
                        answer = (word >> m) & 1
                        obs |= answer << m
                        path = path[1+answer]
                        bill += h.COST[m]
                    outputs.append(values[t, obs])
                for y, votes in enumerate(panels["holdout"]):
                    err = sum((a-((y >> j)&1))**2 for j, a in enumerate(outputs))/4
                    for vote, count in enumerate(votes):
                        for flip, prob in ((0, 1-inversion), (15, inversion)):
                            xor = word ^ vote ^ flip
                            for j, e in enumerate([.04, .07, .04, .07]):
                                prob *= e if xor & (1 << j) else 1-e
                            total += count/597*prob*np.exp(2*(err+.008*bill))
            metrics = raw["populations"][env]["deployed"]["history"]
            self.assertAlmostEqual(np.log(total)/2, metrics["risk"], places=12)

    def test_invalid_law(self):
        plans = h.Plans(limit=0)
        for p in (np.zeros((10, 16)), np.full((10, 16), np.nan), np.ones((2, 2))):
            with self.assertRaises(ValueError):
                h.optimize(p, plans)


if __name__ == "__main__":
    unittest.main()

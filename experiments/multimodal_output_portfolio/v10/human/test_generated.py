"""不下载外部评分，用人工构造的评分和结果摘要复核。"""
import itertools
import json
from pathlib import Path
import sys
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import generated as g
import coupling as c


class Generated(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(8430)
        self.x = rng.integers(1, 6, size=(17, 2, 3))
        self.y = rng.integers(1, 6, size=(17, 2, 3))
        self.i, self.v = map(g.joint, (self.x, self.y))

    def test_replay(self):
        # 独立枚举先导评分的记录索引和可用的最终记录。不得重复利用同一条评分。
        for row, candidates in enumerate(self.x):
            for f, a in itertools.product(range(2), repeat=2):
                truth = np.zeros((5, 5))
                for s, t in itertools.product(range(3), repeat=2):
                    if f == a and s == t:
                        continue
                    truth[candidates[f, s] - 1, candidates[a, t] - 1] += 1 / (6 if f == a else 9)
                np.testing.assert_allclose(truth, self.i[row, f, :, a, :], atol=1.e-14)
        for wrong in (self.x + 6, self.x[..., 1:], self.x.astype(float)):
            with self.assertRaises(ValueError):
                g.joint(wrong)

    def test_prefix_and_evaluation(self):
        for eta in (0., g.ETA):
            cost = g.loss(eta)
            tab = g.estimate(self.i, self.v, cost, 0.)
            trees = g.solve(tab)
            for tree in trees.values():
                observed, _ = g.outcomes(self.i, self.v, tree, cost)
                self.assertAlmostEqual(observed.mean(), sum(tab[r] for r in tree), places=13)
                for prior in (0., 20.):
                    fitted = g.estimate(self.i, self.v, cost, prior)
                    if len(tree) >= 5:
                        # 隐藏查询信息后应精确还原无先导的预期代价。
                        np.testing.assert_allclose(sum(fitted[r[:4]] for r in tree), fitted[2, 0, 2, 0],
                                                   atol=1.e-13, rtol=0.)
            for name in ("adaptive", "both", "threshold"):
                tree = np.array(trees[name])
                self.assertEqual(len({(s, t) for _, s, _, t, _, _ in tree}), 25)
                fixed_i = len(set(tree[:, 0])) == 1
                fixed_j = len(set(tree[:, 2])) == 1
                self.assertTrue(fixed_i or fixed_j)
                if fixed_i:
                    for s in range(5):
                        self.assertEqual(len(set(tree[tree[:, 1] == s, 2])), 1)
                if fixed_j:
                    for t in range(5):
                        self.assertEqual(len(set(tree[tree[:, 3] == t, 0])), 1)

    def test_dynamic_and_threshold_exhaustive(self):
        # 两个小型菜单允许直接枚举 128 棵先导树及 576 对阈值菜单。
        tab = g.estimate(self.i, self.v, g.loss())
        trees = g.solve(tab)
        vals = {k: sum(tab[r] for r in tree) for k, tree in trees.items()}
        lo = np.inf
        for i in range(2):
            for order in (tab, tab.transpose(2, 3, 0, 1, 4, 5)):
                for js in itertools.product(range(2), repeat=5):
                    lo = min(lo, sum(order[i, s, js[s], t].min()
                                     for s in range(5) for t in range(5)))
        self.assertAlmostEqual(vals["adaptive"], lo, places=13)
        self.assertLessEqual(lo, min(vals.values()) + 1.e-13)
        lo = np.inf
        for i, j, a, b in itertools.product(range(2), repeat=4):
            for u, v in itertools.product(range(6), repeat=2):
                lo = min(lo, sum(tab[i, s, j, t, a if s < u else i, b if t < v else j]
                                 for s in range(5) for t in range(5)))
        self.assertAlmostEqual(vals["threshold"], lo, places=13)

    def test_transport(self):
        atoms, _ = c.support()
        cost = g.loss()
        interval = c.transport(cost)
        # 两阶段抽样后，2、3 条评分都能展开成 6 个等质量原子。
        self.assertEqual(len(atoms), 45)
        rng = np.random.default_rng(589)
        perms = list(itertools.permutations(range(6)))
        for i, j in rng.integers(45, size=(8, 2)):
            got = cost[atoms[i], atoms[j][np.array(perms)]].mean(1)
            np.testing.assert_allclose(interval[:, i, j], [got.min(), got.max()], atol=1.e-14)
        left, right = c.encode(self.i), c.encode(self.v)
        tab = c.robust_table(left, right, interval[1], 0.)
        trees = g.solve(tab)
        for tree in trees.values():
            lo, hi = c.extremes(left, right, tree, interval)
            self.assertAlmostEqual(sum(tab[r] for r in tree), hi.mean(), places=13)
            count = c.count_joint(self.i, self.v, tree)
            risk = (count * cost).sum((1, 2)) / 324
            self.assertTrue(np.all(lo <= risk + 1.e-13))
            self.assertTrue(np.all(risk <= hi + 1.e-13))

    def test_ordered_scores(self):
        sets = c.lower_sets()
        self.assertEqual(len(sets), 252)
        self.assertEqual(len(np.unique(sets, axis=0)), 252)
        self.assertTrue(np.all(sets[:, 1:] <= sets[:, :-1]))
        self.assertTrue(np.all(sets[:, :, 1:] <= sets[:, :, :-1]))
        atoms, _ = c.support()
        rng = np.random.default_rng(6272)
        lo, hi = c.worst_event_couplings()
        for i, j in rng.integers(45, size=(10, 2)):
            perms = np.asarray(list(itertools.permutations(range(6))))
            got = sets[:, atoms[i], atoms[j][perms]].mean(2)
            np.testing.assert_array_equal(hi[:, i, j], got.max(1))
            np.testing.assert_array_equal(lo[:, i, j], got.min(1))

    def test_aggregate(self):
        doc = json.loads((HERE / "generated_results.json").read_text())
        coverage = doc["coverage"]
        check = json.loads((HERE / "coupling_results.json").read_text())
        self.assertEqual(check["coverage"], coverage)
        for name, point in doc["1.5"]["score"].items():
            lo, mean, hi = check["risk"][name]
            self.assertAlmostEqual(point, mean)
            self.assertTrue(lo <= mean <= hi)
        self.assertEqual(coverage["overlap"], 743)
        self.assertEqual(sum(coverage["folds"]), coverage["complete"])
        self.assertEqual(coverage["votes_used"], 30 * coverage["complete"])
        self.assertEqual(sum(coverage["folds"][:3]), coverage["train"])
        self.assertEqual(sum(coverage["folds"][3:]), coverage["test"])
        self.assertLessEqual(doc["training_ce"]["adaptive"], min(doc["training_ce"].values()) + 1.e-13)
        for eta in ("0.0", "1.5"):
            scores = doc[eta]["score"]
            for k, (x, _, _, _) in doc[eta]["pairs"].items():
                a, b = k.split("-")
                self.assertAlmostEqual(x, scores[a] - scores[b], places=13)


if __name__ == "__main__":
    unittest.main()

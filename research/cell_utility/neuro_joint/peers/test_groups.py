import json
from pathlib import Path
import unittest

import numpy as np

from .groups import choose,evaluate_membership,matrix,partitions,random_metric,random_triples


class GroupStudy(unittest.TestCase):
    def test_ideal(self):
        target = ((1,3,4,9),(2,5,6,10),(0,7,8,11))
        g = matrix(target)
        best,ranked = choose(g/4)
        self.assertEqual(len(set(p for _,p in ranked)),5775)
        np.testing.assert_array_equal(matrix(best),g)
        r = evaluate_membership(best,ranked,target)
        self.assertEqual((r["ari"],r["rank"]),(1,1))
        self.assertGreater(r["runner_up_gap"],0)

    def test_uniform(self):
        best,ranked = choose(np.full((12,12),1/12))
        self.assertEqual(best,((0,1,2,3),(4,5,6,7),(8,9,10,11)))
        self.assertEqual(ranked[-1][0],ranked[0][0])

    def test_random_marginal(self):
        rng = np.random.default_rng(63)
        a = rng.random((5,12))
        y = np.arange(5)%2
        brier,hit = random_metric(a,7,y,random_triples()[7])
        p = np.stack([a[:,next(g for g in u if 7 in g)].mean(axis=1)
                      for u in partitions(tuple(range(12)))])
        self.assertAlmostEqual(brier,((p-y)**2).mean())
        self.assertAlmostEqual(hit,((p>.5)==y).mean())

    def test_record(self):
        result = json.loads(Path(__file__).with_name("group_results.json").read_bytes())
        self.assertEqual(result["partition"]["ari"],1.)
        self.assertEqual(result["n"],23897)
        for item in result["panels"].values():
            self.assertEqual(item["group"],item["teacher"])
            self.assertLess(item["minus_self"]["interval"][1],0)
            self.assertFalse(item["passes"])

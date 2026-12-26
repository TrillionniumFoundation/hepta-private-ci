from fractions import Fraction as Q
import unittest

import numpy as np

from flex_data import INF
from pool_dp import optimize, TICKS, law, record
from table_dp import aggregate, execute, validate


def exhaustive(prices, cut):
    # Explicitly branch on ordered histories. No preaggregated states or DP tables.
    def visit(rows, seen):
        k = len(seen)
        scores = [[] for _ in TICKS]
        if k == 6 or any(rows[0][i] < INF for i in seen):
            hit = sum(min(x[i] for i in seen) == min(x) for x in rows)
            for p,t in enumerate(TICKS):
                def terminal(correct):
                    r = 10*correct - k
                    return 20*r - 100*max(0,-r-t) - 2*(k+1) - 5*t
                scores[p].append((hit*terminal(1)+(len(rows)-hit)*terminal(0),hit))
        for i in range(6):
            if i in seen:
                continue
            groups = {}
            for row in rows:
                x = row[i]
                sym = 0 if x == INF else 1 if cut is None or x <= cut else 2
                groups.setdefault(sym, []).append(row)
            sub = [visit(group, seen+(i,)) for group in groups.values()]
            for p in range(len(scores)):
                scores[p].append(tuple(sum(q[p][m] for q in sub) for m in range(2)))
        return [max(v) for v in scores]
    return visit(prices.tolist(), ())


class PooledControl(unittest.TestCase):
    def setUp(self):
        self.rows = np.array([[75,INF,150,250,250,INF],[250,INF,INF,100,100,150],
                              [100,75,150,250,150,150],[250,INF,150,100,100,100]])

    def test_exhaustive(self):
        for cut in (None, 100):
            table = np.vstack([self.rows, np.array([[INF]*6])])
            (tree,bins),_,profile = optimize(aggregate(table,cut),cut)
            self.assertEqual([(s,h) for e,s,h in profile], exhaustive(table, cut))
            self.assertEqual(record(execute(tree, table)[0]), bins)
            validate(tree)

    def test_local_can_lose(self):
        table = np.repeat(self.rows, [2,42,7,3], axis=0)
        (global_tree,a),(local_tree,b),_ = optimize(aggregate(table,None), None)
        self.assertEqual(law(a).j()-law(b).j(), Q(1,120))
        self.assertEqual((global_tree.hits,local_tree.hits), (54,54))
        self.assertEqual((law(a).calls,law(b).calls), (174,169))
        self.assertEqual((global_tree.total200, local_tree.total200), (9942,9852))
        for t,hist in ((global_tree,a),(local_tree,b)):
            self.assertEqual(record(execute(t, table)[0]), hist)
            validate(t)

    def test_split_off_label(self):
        stats = aggregate(self.rows, None)
        stats[0,1] = 1
        with self.assertRaisesRegex(ValueError,"stop count"):
            optimize(stats,None)
        with self.assertRaisesRegex(ValueError,"outcomes"):
            law([1]*12)

    def test_empty_path(self):
        table = np.full((2,6),INF)
        (t,hist),_,_ = optimize(aggregate(table,None),None)
        self.assertEqual(law(hist).j(), Q(43,100))
        self.assertEqual(execute(t,self.rows)[2].tolist(),[6]*4)

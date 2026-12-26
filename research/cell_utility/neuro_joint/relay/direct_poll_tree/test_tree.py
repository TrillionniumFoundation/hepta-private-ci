from itertools import product
from fractions import Fraction as F
import unittest
from ..direct_queue.test_queue import mock
from ..direct_poll_stop.policy import partition
from .profiles import worlds,price_bounds
from .optimize import build,solve,evaluate


def brute(node,price,loss):
    values = [node.weight*v-price*node.bill for v,j in node.outcomes
              if loss is None or v-price*node.largest>=-loss]
    if node.children:
        values.extend(sum(group) for group in product(*(brute(v,price,loss)
                                                       for v in node.children.values())))
    return values


class Cases(unittest.TestCase):
    def test_branch(self):
        # Both worlds pay before distinguishing, second world cannot recover the payment.
        start = ("poll",0,0)
        cases = [(1,[(start,[(0,0,0,0)],obs),
                     (("assign",0,i),[(0,2,1,0),(reward,2,1,1)],None)])
                 for obs,i,reward in ((b"a",0,1000),(b"b",1,-1000))]
        tree,nodes,branches = build(cases)
        self.assertEqual(branches,1)
        for threshold,best in ((None,994),(3,994),(2,0),(0,0)):
            self.assertEqual(solve(tree,nodes,1,threshold),best)
            stats = evaluate(tree,cases,1,threshold,best)
            self.assertEqual(stats["mean"],F(best,2))

    def test_mask(self):
        # Identical replies with different terminal charges cannot split.
        profiles = [(1,[(("poll",0,2),[(0,0,0,0)],b"a"),
                        (("assign",0,0),[(0,b,1,0),(10,b,1,1)],None)]) for b in (2,12)]
        tree,nodes,branches = build(profiles)
        self.assertEqual((len(nodes),branches),(2,0))
        self.assertEqual(solve(tree,nodes,1,None),4)
        self.assertEqual(solve(tree,nodes,1,0),0)

    def test_zero_width(self):
        examples = [(w,[(("poll",0,2),[(0,0,0,0)],b"b"),
                         (("assign",0,2),[(0,b,1,0),(4,b,1,1)],None)]) for w,b in ((1,2),(0,4))]
        tree,nodes,_ = build(examples)
        self.assertEqual(solve(tree,nodes,1,0),0)
        self.assertEqual(solve(tree,nodes,1,None),1)

    def test_exhaustive(self):
        rates = (F(1,2),F(1,4),F(3,5))
        for bits in product((0,1),repeat=4):
            tasks = mock([(0,1),(1,2),(2,5),(4,10)],bits)
            traces,loss = partition(tasks,rates)
            for grid in (True,False):
                cases,segments = worlds(tasks,rates,traces,loss,True,grid)
                tree,nodes,_ = build(cases)
                for price in (0,1):
                    limits = price_bounds(segments,cases,price,0)
                    for L in (0,100,None):
                        actual = solve(tree,nodes,price,L)
                        self.assertEqual(actual,max(brute(tree,price,L)))
                        row = evaluate(tree,cases,price,L,actual)
                        self.assertLessEqual(row["mean"],limits["omniscient"])


if __name__=="__main__":
    unittest.main()

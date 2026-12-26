import unittest
from fractions import Fraction as F
from itertools import product
from ..direct_needed_bits.certificate import forced
from .form import inequalities,earliest,holds
from .solver import solve,verify,dual_bound
from .query import next_bit


class Cover(unittest.TestCase):
    def test_weighted_masks(self):
        prior = (F(2,3),F(1,2),F(1,3))
        items = [(j,j%3,w) for j,w in enumerate((1,2,1,2,1))]
        for truth_bits in product((0,1),repeat=5):
            truth = dict(enumerate(truth_bits))
            context = [(1,items[:j]) for j in range(6)]
            actions = [(0,0,forced(prior,s,truth,n,2)) for n,s in context]
            rows = inequalities(prior,actions,context,truth)
            best = 6
            for mask in product((0,1),repeat=5):
                paid = {j:v for j,v in truth.items() if mask[j]}
                enough = all(forced(prior,s,paid,n,2)==a[2]
                             for (n,s),a in zip(context,actions,strict=True))
                self.assertEqual(holds(rows,paid),enough)
                if enough:
                    best = min(best,len(paid))
            purchased,cert = solve(rows)
            self.assertEqual((cert["lower"],len(purchased)),(best,best))

    def test_earliest(self):
        rows = [([(1,1),(2,1)],1),([(1,1),(2,1),(0,1)],2)]
        result = earliest(rows,[(0,0,0)]*3,{2:1,1:1,0:1})
        self.assertEqual(result["minimum"],2)

    def test_dual_gap(self):
        # Four vertices, every edge needs one endpoint. LP=2, integral=3.
        rows = [([(i,1),(j,1)],1) for i in range(4) for j in range(i+1,4)]
        chosen,result = solve(rows)
        self.assertEqual((result["lower"],result["upper"]),(3,3))
        self.assertGreater(result["split"],0)
        with self.assertRaises(ValueError):
            verify(rows,sorted(chosen),("impossible",))
        with self.assertRaises(ValueError):
            dual_bound(rows,[(0,-1)])

    def test_ambiguity(self):
        prior = (F(1,2),)*3
        event = [(1,0,2),(5,1,1),(9,2,1)]
        self.assertEqual(next_bit(prior,event,{}),1)
        self.assertEqual(next_bit(prior,event,{1:0}),5)


if __name__=="__main__":
    unittest.main()

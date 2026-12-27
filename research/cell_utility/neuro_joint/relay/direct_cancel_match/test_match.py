import unittest
from fractions import Fraction as F
from itertools import permutations,product
from random import Random
from collections import Counter
from .couple import occupancy,joint,sample,matching
from .risk import moments,risk
from .wire import MODES,exchange,upload,decode


class Test(unittest.TestCase):
    def test_small(self):
        sets = [(1,2,3),(1,3),(1,2),(3,4)]
        for a,b in product(sets,repeat=2):
            oracle = joint(a,b,"rank")
            order = list(permutations(set(a)|set(b)))
            counts = Counter((min(a,key=r.index),min(b,key=r.index)) for r in order)
            for key,w in oracle.items():
                self.assertEqual(w,F(counts[key],len(order)))
            merged = joint(a,b,"pair")
            self.assertEqual(sum(w for (i,j),w in merged.items() if i==j),F(len(set(a)&set(b)),max(len(a),len(b))))
            for i in range(5):
                self.assertGreater(merged[sample(a,b,Random(i))],0)

    def test_bounds(self):
        triangle = {0:(1,2),1:(2,3),2:(1,3)}
        law,low = occupancy(triangle,rank=True)
        self.assertEqual(low,F(3,2))
        self.assertEqual(sum(law.values()),2)
        self.assertTrue(all(len(set(t))>=2 for t in product(*triangle.values())))
        case = {0:(1,2),1:(1,3),2:(1,)}
        self.assertEqual(occupancy(case),occupancy(case,((0,1),)))
        independent = sum(occupancy(triangle)[0].values())
        self.assertGreater(independent,sum(law.values()))
        for a,b in ((0,1),(1,2),(0,2)):
            self.assertLess(sum(occupancy(triangle,((a,b),))[0].values()),independent)

    def test_score_variance(self):
        keys = {0:(1,2),1:(1,2)}
        values = {i:{1:F(-1),2:F(2)} for i in keys}
        stats,means,prob = moments(values)
        for rule in ("pair","rank"):
            extra,both = risk(keys,values,rule,((0,1),),means,prob)
            self.assertEqual(extra,stats["variance"])
            self.assertEqual(both,F(1,4))

    def test_frames(self):
        day = "2000-01-01"
        a,b,c = [(key,day) for key in ("A","BB","CCC")]
        rows = ((a,b),(a,c),(b,c))
        data = upload(15,rows,True)
        self.assertEqual(decode(data,15,True),rows)
        with self.assertRaises(ValueError):
            decode(data,16,True)
        with self.assertRaises(ValueError):
            decode(data+b"x",15,True)
        keys = dict(enumerate(rows))
        owners = {0:0,1:4,2:5}
        self.assertEqual(len(matching(keys,owners)),1)
        for mode in MODES:
            found,pairs,stats = exchange(mode,keys,owners,4,5,lambda x:(a,b,c).index(x))
            self.assertTrue(all((a,b,c)[v]==x for x,v in found.values()))
            self.assertEqual(stats["bytes"],sum(stats[k] for k in ("upload","reply","ack","seed")))
            empty = exchange(mode,{}, {},1,6,lambda x:None)[2]
            self.assertEqual(empty["calls"],0)
            self.assertEqual(empty["bytes"],0 if mode=="local" else 98+84*int(mode=="rank"))

from collections import Counter
from itertools import product
from random import Random
from unittest import TestCase

from .bounds import task,summarize


class BoundsTests(TestCase):
    def test_small_binary(self):
        for a,b,r,s in product(range(5),repeat=4):
            x = [int(i<a) for i in range(4)]
            y = [int(i<b) for i in range(4)]
            g = [int(i<r) for i in range(4)]
            z = [int(i<s) for i in range(4)]
            row = task(x,y,g,[0]*4,z)
            free = task([0]*4,[0]*4,g,[0]*4,z)
            self.assertEqual(free["partial"],(10*max(0,r+s-4)-r,10*min(r,s)-r))
            self.assertEqual(bool(row["hist"]),row["maximum"]==r)
            self.assertEqual(row["four"],a==b)

    def test_incomplete(self):
        data = task([1,1,2,None],[1,2,2,None],[1,1,0,1],[1,1,0,1],[1,0,1,1])
        self.assertFalse(data["four"])
        self.assertEqual(data["maximum"],1)
        self.assertEqual(data["partial"],(-23,-3))
        stats = summarize([data])
        self.assertIsNone(stats["conditional"])
        self.assertEqual(stats["affected"],3)
        self.assertEqual(stats["maximum"]["fraction"],2/3)
        self.assertEqual(stats["impossible"],1)

    def test_aligned(self):
        data = task([1,2,3,4],[1,3,2,4],[0,1,0,0],[0]*4,[0,0,1,0])
        self.assertTrue(data["four"])
        self.assertTrue(data["feasible"])
        self.assertEqual(data["hist"],{9:6})
        stats = summarize([data])
        self.assertEqual(stats["fixed"]["unknown"],1)
        self.assertEqual(stats["maximum"]["unknown"],0)
        self.assertEqual(stats["conditional"]["probability"],1.)

    def test_convolution(self):
        rng = Random(174)
        for _ in range(12):
            data = [task([0]*4,[0]*4,*[[rng.randrange(2) for _ in range(4)] for _ in range(3)])
                    for _ in range(3)]
            exact = Counter(sum(row) for row in product(*(list(x["hist"].elements()) for x in data)))
            result = summarize(data)["conditional"]
            self.assertEqual(result["assignments"],24**3)
            self.assertEqual(result["positive"],sum(v for g,v in exact.items() if g>0))
            self.assertEqual(result["negative"],sum(v for g,v in exact.items() if g<0))
            self.assertEqual(result["zero"],exact[0])

    def test_no_switch(self):
        r = task(["a"]*4,["b"]*4,[0]*4,[1]*4,[0]*4)
        self.assertFalse(r["four"])
        self.assertEqual(r["hist"],{0:24})
        stats = summarize([r])
        self.assertEqual(stats["affected"],0)
        self.assertIsNone(stats["conditional"])
        self.assertIsNone(stats["maximum"]["fraction"])

    def test_fixed_selection_and_random_selection_differ(self):
        from .bounds import source_covariance
        g = y = [1,0,0,0]
        z = [0]*4
        r = task([0]*4,[0]*4,g,y,z)
        stats = summarize([r])
        self.assertEqual(stats["conditional"]["mean"],r["observed"]/40)
        self.assertEqual(source_covariance(g,y),3/16)
        fixed_minus_random_gate = -3/16
        self.assertEqual(stats["conditional"]["mean"]+fixed_minus_random_gate+source_covariance(g,y),
                         r["observed"]/40)

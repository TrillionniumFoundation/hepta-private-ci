from fractions import Fraction as F
from itertools import product,combinations
import unittest

from hard_exact import S,assess,minimum,dot,independent


class Exact(unittest.TestCase):
    def test_opposing_labels(self):
        x=(1,1,1)
        record,out=assess((0,0,0),[],[(x,1),(x,-1)])
        self.assertEqual((record["reason"],record["rank"],record["augmented_rank"],out),
                         ("conflict",1,2,(0,0,0)))

    def test_nonduplicate_inconsistent(self):
        cases=[((i,j,1),1 if i!=j else -1) for i,j in product(range(2),repeat=2)]
        record,_=assess((0,0,0),[],cases)
        self.assertEqual((record["reason"],record["rank"],record["augmented_rank"]),
                         ("dependence",3,4))

    def test_norm_and_rounding(self):
        a,w=assess((0,0,0),[],[((1,1,1),1)])
        self.assertEqual((a["norm2"],a["goal_error"],a["reason"],w),(F(1,3),1,"round_values",(0,0,0)))
        a,w=assess((0,0,0),[(0,0,1)],[((1,0,1),1)])
        self.assertEqual((a["norm2"],a["reason"],w),(F(1),"changed",(S,0,0)))
        a,w=assess((0,0,0),[],[((0,0,1),1),((1,0,1),-1)])
        self.assertEqual((a["reason"],a["norm2"],w),("radius",F(5),(0,0,0)))

    def test_small_integer_witness(self):
        domain=[(*bits,1) for bits in product(range(2),repeat=2)]
        for n in range(1,5):
            for rows in combinations(domain,n):
                for w in product(range(-1,2),repeat=3):
                    eq=[(x,dot(x,w)) for x in rows]
                    base,rank,conflict,bad=independent(eq,n,3)
                    self.assertEqual((rank,conflict,bad),(min(n,3),False,False))
                    a=minimum(base,3)
                    self.assertTrue(all(dot(x,a)==r for x,r in eq))
                    rest=tuple(x-y for x,y in zip(w,a))
                    self.assertEqual(dot(a,rest),0)
                    self.assertEqual(dot(a,a)+dot(rest,rest),dot(w,w))

    def test_no_floating_targets(self):
        with self.assertRaisesRegex(ValueError,"observation"):
            assess((0,0),[],[((1,1),1.0)])

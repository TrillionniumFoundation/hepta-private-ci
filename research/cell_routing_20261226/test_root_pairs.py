"""Tiny enumeration, exact product oracle and actual archived inputs."""
from decimal import Decimal,localcontext
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from math import prod
from types import ModuleType
import json
import unittest

from root_pairs import (BET,PINS,ROOT,T,bounds,certified,pair_log,report,second,
                        sign_bounds,sign_tail)


def original():
    src=(ROOT/"root_scope_core.py").read_bytes()
    if sha256(src).hexdigest()!=PINS["root_scope_core.py"]:
        raise ValueError("scope code")
    m=ModuleType("root_scope_core")
    exec(compile(src,"root_scope_core.py","exec"),m.__dict__)
    return m


class RootPairs(unittest.TestCase):
    def test_log(self):
        with localcontext() as ctx:
            ctx.prec=90
            for q in [F(i,77) for i in range(1,242,11)]+[F(2)**i for i in (-255,-1,0,1,64)]:
                a,b=bounds(q)
                x=F((Decimal(q.numerator)/Decimal(q.denominator)).ln())
                self.assertLessEqual(a,x)
                self.assertLessEqual(x,b)
                self.assertLessEqual(b-a,F(1,10**18))
        for q in (0.125,F(0),F(-1)):
            self.assertRaises(ValueError,bounds,q)

    def test_actor(self):
        m=original()
        for p,a,l,r,s in product([F(i,16) for i in range(17)],(4,5),(4,5),(4,5),(True,False)):
            x,tx=m.root_difference(a,l,p,s)
            y,ty=m.root_difference(a,r,p,s)
            self.assertTrue(x==y or not (x and y))
            self.assertGreaterEqual(x*y,0)
            self.assertEqual(tx,ty)
            self.assertLessEqual(abs(x-y),2)
            self.assertEqual((x>y)-(x<y),(x>0)-(x<0)-(y>0)+(y<0))
        for a in range(4):
            self.assertEqual(m.root_difference(a,a,None,True),(0,0))

    def test_signs(self):
        bins={}
        for seq in product(((1,1),(-1,-1),(1,0),(-1,0),(0,1),(0,-1),(0,0)),repeat=5):
            a,b=zip(*seq,strict=True)
            x,y=((v.count(1),v.count(-1)) for v in (a,b))
            if sum(x)+sum(y)>5:
                continue
            w=sum(l>r for l,r in seq)
            loss=sum(l<r for l,r in seq)
            bins.setdefault((x,y),set()).add((w,loss))
        for (x,y),pairs in bins.items():
            d=sign_bounds(x,y,5)
            self.assertEqual(set(range(d["wins"][0],1+d["wins"][1])),{w for w,l in pairs})
            self.assertEqual({w-l for w,l in pairs},{d["net"]})
            tails=[sign_tail(w-l,w+l) for w,l in pairs]
            self.assertEqual([min(tails),max(tails)],list(map(F,d["p_range"])))
        self.assertRaises(ValueError,sign_bounds,(1,2),(2,1),5)

    def test_capped_floor(self):
        m=original()
        for values in ([F(2)]*220+[F(-2)]*4,[F(-2)]*9,[F(0)]*13,
                       [F(3,5),F(-2),F(2),F(-3,7)]*2):
            mix=m.ConservativeMixture(-2,2,T,alpha=F(1,2))
            for x in values:
                mix.update(x)
            d=mix.record()
            for c,e in zip(BET,d["component_lower"],strict=True):
                b=second(sum(values),len(values),F(e),c)
                self.assertLessEqual(sum(x*x for x in values),b)
        self.assertRaises(ValueError,second,F(0),3,F(2))

    def test_exact_pair(self):
        for v in ([F(-2)]*7,[F(2)]*8,[F(0)]*2,[F(-2),F(4,7),F(2)]):
            for c in BET:
                p=prod(1+c*x/2 for x in v)
                lower=pair_log(sum(v),sum(x*x for x in v),c)
                self.assertLessEqual(lower,bounds(p)[1])
                self.assertLessEqual(bounds(p)[0],c*sum(v)/2)

    def test_archives(self):
        d=report()
        self.assertEqual(len(d["pairs"]),12)
        self.assertEqual([x["signs"]["net"] for x in d["pairs"] if x["right"]=="ball_direct"],
                         [111,395,111,405])
        self.assertTrue(all(x["product_range"][1]["log_upper_micro"]<0 for x in d["pairs"]))
        self.assertFalse(d["promotion"])
        self.assertEqual(d["fresh_worlds"],0)

    def test_reject(self):
        s,z=(json.loads((ROOT/n).read_bytes()) for n in PINS if n.endswith(".json"))
        z["rows"][0]["candidate_OOD_root_tail_exact"]="1/2"
        self.assertRaises(ValueError,certified,(s,z))


if __name__=="__main__":
    unittest.main()

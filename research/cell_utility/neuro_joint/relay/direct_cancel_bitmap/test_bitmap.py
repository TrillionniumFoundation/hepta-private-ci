from fractions import Fraction as F
from unittest import TestCase
from .sketch import (WIDTHS,TYPES,mean,estimate,build,combine,encode,
                     decode,project,reduce)


def data(n,start=0):
    return {(str(k),"2024-05-16"):"available" for k in range(start,start+n)}


class Test(TestCase):
    def test_nearest(self):
        m = 32
        expected = [F(m)*(1-F(m-1,m)**d) for d in range(m+1)]
        self.assertEqual(expected,[mean(m,d) for d in range(m+1)])
        for n in (1,2,8,32):
            for s in range(1,m+1):
                for b in range(1,s+1):
                    lo = max(b,(s+n-1)//n)
                    optimum = min(range(lo,s+1),key=lambda d:abs(expected[d]-b))
                    self.assertEqual(estimate(m,b,s,n),optimum)
                    self.assertEqual(estimate(m,b,s,n,True),lo)
        for b,s,n in [(0,1,2),(2,1,2),(3,33,2),(1,1,0)]:
            with self.assertRaises(ValueError):
                estimate(m,b,s,n)

    def test_edges(self):
        for m in WIDTHS:
            empty = build({},m,0,None)
            self.assertEqual(len(encode(empty,m)),34)
            left = build(data(m),m,0,None)
            self.assertEqual(len(encode(left,m)),34+m//8)
            self.assertEqual(decode(encode(left,m),m),left)
            self.assertEqual(combine(left,empty,m),left)
            other = build(data(1),m,0,None)
            over = combine(left,other,m)
            self.assertEqual(over[1],{})
            self.assertEqual(project(over,m,2,False)["3"],(0,m+1,0))
            self.assertEqual(combine(over,other,m)[1],{})
            valid = encode(other,m)
            for bad in (b"",valid[:-1],valid+b"x",valid[:34]+bytes(m//8),
                        valid[:34]+(3).to_bytes(m//8,"big")):
                with self.assertRaises(ValueError):
                    decode(bad,m)

    def test_repeated_and_disjoint(self):
        local = [data(1) for i in range(8)]
        for m in WIDTHS:
            target = None
            for mode in TYPES:
                result,root,bill = reduce(local,m,0,mode,0)
                self.assertEqual(bill["wire"],7*(92+m//8))
                self.assertEqual(bill["sketches"],7)
                if mode!="scoped":
                    self.assertEqual(result["3"],(0,1,0))
                if target is None:
                    target = bill
                self.assertEqual(bill,target)
            apart = [data(1,i) for i in range(8)]
            _,root,wire = reduce(apart,m,0,"estimated",0)
            self.assertEqual(root,build(data(8),m,0,None))
            self.assertEqual(wire,target)

    def test_charged_then_discarded(self):
        result,root,bill = reduce([data(20),data(20)],32,0,"estimated",100)
        self.assertEqual(result["3"],(0,40,0))
        self.assertEqual(root[1],{})
        self.assertEqual(bill["wire"],96)

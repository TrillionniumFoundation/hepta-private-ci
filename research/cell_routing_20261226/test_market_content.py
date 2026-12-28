from fractions import Fraction
from itertools import product
from pathlib import Path
import unittest

from massive_panel import body
from market_content_proof import BITS,SETS,blocks,certify,data,gap,mix,offers,optimum,summarize,verify


class Admission(unittest.TestCase):
    def test_archive(self):
        r=certify(data())
        p=Path(__file__).with_name("market_content_proof.json")
        self.assertEqual(body(r)+b"\n",p.read_bytes())
        self.assertEqual(r["uniform"],"52350831/55756373")
        self.assertEqual(r["partitions"],877)
        self.assertEqual(r["switches"],[34,38,42,46])

    def test_dp(self):
        for v in data():
            w,p=optimum(v)
            alt=[0]
            for s in SETS:
                alt.append(max([v[s]]+[alt[j]+alt[s^j] for j in range(1,s) if j&s==j]))
                self.assertEqual(sum(p[s]),s)
                self.assertEqual(len(blocks(s)),[1,1,2,5,15,52,203][s.bit_count()])
                for a in p[s]:
                    self.assertEqual(sum(x&a for x in p[s]),a)
            self.assertEqual(tuple(alt),w)

    def test_join_with_exit(self):
        d=data()
        proof=certify(d)
        for t in product(range(4),repeat=4):
            if not any(t):
                continue
            v=mix(d,t)
            r=summarize(v)
            w,_=optimum(v)
            support=proof["certificates"][int(gap(v)>0)]
            self.assertEqual(w,tuple(sum(v[i] for i in p) for p in support))
            self.assertLessEqual(Fraction(proof["uniform"]),Fraction(r["threshold"]))
            self.assertEqual(r["cost"],v[49]+v[2]+v[4]+v[8]-v[63])
            self.assertLess(v[63],sum(v[i] for i in BITS))
            self.assertLess(sum(v[i] for i in BITS),w[63])

    def test_refuse_corrupt_allocation(self):
        v=data()[0]
        w,p=optimum(v)
        def check(x):
            with self.assertRaises(ValueError):
                verify(v,w,x)
        x=offers(v,w)
        x[63][8]+=1
        check(x)
        x[63][2]-=1
        check(x)
        x=offers(v,w)
        x[48][16]-=1
        x[48][32]+=1
        check(x)
        x=offers(v,w)
        del x[63]
        check(x)

    def test_homogeneity(self):
        v=mix(data(),[0,9,3,100])
        w,_=optimum(v)
        x=offers(v,w)
        h=10**30
        u=[z*h for z in v]
        z,_=optimum(u)
        self.assertEqual({s:{i:h*n for i,n in r.items()}for s,r in x.items()},offers(u,z))
        self.assertEqual(summarize(v)["threshold"],summarize(u)["threshold"])

    def test_bad_inputs(self):
        for t in ([1.,0,0,0],[-1,0,0,0],[False,0,0,0],[0]*4,[0]):
            self.assertRaises(ValueError,mix,data(),t)
        self.assertRaises(ValueError,optimum,[0]*64)
        self.assertRaises(ValueError,certify,data()[::-1])

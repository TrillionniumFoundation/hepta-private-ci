from fractions import Fraction as F
from pathlib import Path
import json
import unittest
import numpy as np

import slot_cert as c


class Proof(unittest.TestCase):
    def test_rational(self):
        a = np.array([0.,.1,-1.e24,np.nextafter(0.,1.)])
        w,q = c.dyadic(a)
        self.assertEqual([F(i,q) for i in w],list(map(F,a)))
        for v in (F(0),F(3,4),F(1,10**61),F(11),F(2**90,9)):
            b = c.upper_sqrt(v)
            self.assertGreaterEqual(b*b,v)
            if b>0:
                self.assertLess((b-F(1,10**24))**2,v)

    def scalar(self,w,y):
        return c.certificate(np.ones((2,1)),np.array([[0.],[1.]]),np.array([[1.],[0.]]),
                     np.zeros(2,int),np.array([[float(w)]]),np.array([[0.,float(y)],[0.,0.]]),1,1,.5)

    def test_exact(self):
        q = self.scalar(.5,1.)
        self.assertEqual(F(q["station"]),0)
        self.assertEqual(F(q["primal"]),F(1,4))
        self.assertEqual(F(q["gap"]),F(1,2*c.N))
        self.assertEqual(q["deficient"],0)
        q = self.scalar(0,0)
        self.assertEqual(F(q["violation"]),F(1,2))
        self.assertEqual(q["deficient"],1)
        self.assertEqual(F(q["primal"]),F(c.N,8))
        self.assertEqual(F(q["lower"]),0)
        with self.assertRaises(ValueError):
            self.scalar(.5,-1)

    def test_full(self):
        # In the scalar system the exact optimizer is N/(2N+4).
        opt = F(c.N,2*c.N+4)
        val = opt*opt+c.N*(F(1,2)-opt)**2/2
        for d in (-1.,-.25,.1,.75,1.):
            for y in (0.,.1,1.,23.):
                record = self.scalar(d,y)
                self.assertLessEqual(F(record["lower"]),val)
                self.assertGreaterEqual(F(record["primal"]),val)
                self.assertLessEqual(abs(F(d)-opt),F(record["distance"]))

    def test_table(self):
        def read(file):
            return json.loads(Path(__file__).with_name(file).read_bytes())
        for tag,rows in read("slot_cert.json").items():
            for idx,r in enumerate(rows):
                self.assertEqual(r["idx"],idx)
                self.assertEqual(r["matrix"],read("slot_fast.json")[tag][idx]["matrix"])
                p = r["proof"]
                self.assertEqual(F(p["primal"])-F(p["lower"]),F(p["gap"]))
                self.assertEqual(F(p["station"])+F(p["complementarity"]),F(p["gap"]))
                self.assertGreaterEqual(F(p["distance"])**2*F(p["penalty"]),2*F(p["gap"]))
                self.assertLess(F(p["gap"]),F(4,10**14))
                self.assertGreater(p["deficient"],0)
                self.assertEqual([c.stamp(p[n]) for n in ("primal","gap")],p["residual_ids"])

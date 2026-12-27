"""Validate the interval argument and the declared model comparisons."""
from fractions import Fraction
from pathlib import Path
import json
import unittest

import numpy as np

from collect_stats import EPOCHS,digest
from span_cert import P,certify,classify,element,encoded,original
from span_inputs import banks,fixtures,public,stamp
from span_study import cohorts

HERE = Path(__file__).resolve().parent


class Certificate(unittest.TestCase):
    def test_intersections(self):
        unit = 1<<P
        for a,b,c in ((0,3,0),(0,0,0),(7,7,7),(3,7,1),(17,23,13),(710,711,700)):
            lo,hi = element(c,a,b)
            self.assertLessEqual(hi-lo,1)
            self.assertLessEqual((lo-unit)**2*a*b,(c*unit*16)**2)
            self.assertGreaterEqual((hi-unit)**2*a*b,(c*unit*16)**2)
        with self.assertRaises(ValueError):
            element(12,3,10)

    def test_sign_and_tie(self):
        # Diagonal two-point training and an exact tie at the test threshold.
        x = np.array([[2.,0.],[0.,2.],[2.,-2.],[1.5,-1.75],[0.,0.]])
        y = np.array([[1,0,1,0],[0,1,1,0]])
        for p in (0,8,16):
            lo,hi,u = box = certify(encoded(x,2,p),[0,1],y,2)
            self.assertTrue(np.array_equal(classify(box,True),[[1,0,0,0],[0]*4,[0]*4]))
            self.assertTrue(np.array_equal(lo,hi))
            self.assertEqual(Fraction(lo[1,2],u),Fraction(-1,16))
        unit = 1<<32
        row = np.array([unit//2-129,unit//2-128,unit//2-127,unit//2])
        self.assertEqual(classify((row,row,unit)).tolist(),[0,1,1,1])
        self.assertEqual(classify((row,row,unit),True).tolist(),[0,0,0,1])
        self.assertEqual(classify((row-1,row+1,unit)).tolist(),[-1,-1,1,1])

    def test_rational_witness(self):
        # Inputs with equal active counts and different overlap, so the kernel is rational.
        x = np.array([[4,0,0,1],[0,4,0,1],[0,0,4,1],[4,0,0,1],[0,0,0,1]])
        y = np.array([[1,0,1,0],[0,1,1,0]])
        l,h,u = certify(original(x,2),[0,1],y,2)
        for r,(a,b) in enumerate(((1,1),(17,1),(1,1))):
            for j in range(4):
                v = Fraction((21*a-b)*int(y[0,j])+(21*b-a)*int(y[1,j]),440)
                self.assertLessEqual(Fraction(l[r,j],u),v)
                self.assertGreaterEqual(Fraction(h[r,j],u),v)
        with self.assertRaises(ValueError):
            certify(original(x,2),[1,1],y,2)

    def test_common_fit_and_lock(self):
        _,_,x,_,b,z = public()
        self.assertLess(np.max(np.abs(x[:128,:-1]-z[:128]@b)),1e-10)
        self.assertEqual(len(b),103)
        locked = json.loads((HERE/"span_basis.json").read_bytes())
        self.assertEqual(digest(fixtures(HERE)[1][0]["scope"]),locked["scope"])
        matrix = dict(banks(x,z))
        self.assertEqual(len(matrix),8)
        self.assertEqual(stamp(np.rint(matrix["p31"]*256),"<i2"),locked["deployed"]["terms"])
        self.assertEqual(stamp(np.rint(matrix["unit31"]*256),"<i2"),locked["deployed"]["q"])
        self.assertEqual([len(a) for a,y in cohorts(x,HERE).values()],[36,83,45])

    def test_complete_record(self):
        audit = json.loads((HERE/"span_report.json").read_bytes())
        decisions = json.loads((HERE/"span_rounded.json").read_bytes())
        self.assertEqual(len(decisions),75)
        self.assertEqual(digest({k:[v,v] for k,v in decisions.items()}),audit["plans"])
        for k,row in audit["results"].items():
            groups = [row] if k.startswith("kernel_") else [row[j] for j in EPOCHS]
            for d in groups:
                self.assertEqual(d["regular"],d["strict"])
                for receipt in d["cert"].values():
                    self.assertEqual(receipt["conflicts"],[])
                    self.assertEqual(receipt["ambiguous"],0)
                    self.assertEqual(receipt["matched"]+receipt["changed"],2048)
        for epoch in EPOCHS:
            self.assertEqual(decisions["kernel_"+epoch],decisions["p103_0_"+epoch])


if __name__=="__main__":
    unittest.main()

from fractions import Fraction
import unittest
import numpy as np
from .witness import witness


class Intervals(unittest.TestCase):
    def test_boundary(self):
        y = np.array([[1.,0.,-1.],[1.,1.,0.],[1.,2.,3.],[1.,1.000001,-1.]],dtype=np.float32)
        r = np.ones((4,1),np.float32)
        s = np.array([[10.,9.],[5.,4.],[1.,2.],[1.000002,1.]])
        self.assertEqual(witness(y,r,s,[0,1]).tolist(),[True,False,False,False])
        with self.assertRaises(ValueError):
            witness(y,r,s,[0,0])
        with self.assertRaises(ValueError):
            witness(y,r*0,s,[0,1])

    def test_exact(self):
        gen = np.random.default_rng(818)
        for kind in (np.float32,np.float64):
            raw = gen.normal(size=(2000,9)).astype(kind)
            norm = gen.uniform(.01,10,size=(len(raw),1)).astype(kind)
            ids = [2,5,8,3]
            scores = raw[:,ids].astype(float)*norm+gen.normal(size=(len(raw),1))
            scores[::3] += gen.normal(size=(len(raw[::3]),4))
            accept = witness(raw,norm,scores,ids)
            self.assertGreater(accept.sum(),100)
            for row,d,s in zip(raw[accept],norm[accept,0],scores[accept],strict=True):
                delta = [Fraction(float(row[i]))*Fraction(float(d))-Fraction(t)
                         for i,t in zip(ids,s,strict=True)]
                top = sorted(Fraction(float(q)) for q in row)
                self.assertGreater((top[-1]-top[-2])*Fraction(float(d)),max(delta)-min(delta))
                self.assertEqual(row.argmax(),ids[s.argmax()])

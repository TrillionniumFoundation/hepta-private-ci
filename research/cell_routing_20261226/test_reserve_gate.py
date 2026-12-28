import unittest
import numpy as np

from reserve_gate import calibrate,change,counts,criterion,indicators,remap
from reserve_source import reserve,unique


class Test(unittest.TestCase):
    def test_partition(self):
        y=np.arange(15000)%150
        parts=reserve(y.tolist())
        self.assertEqual([len(g) for g in parts],[1800,48,12000,1152])
        self.assertEqual(sorted(sum(parts,[])),list(range(15000)))
        self.assertEqual(unique([" A "],["a","B","b ","d"]).tolist(),[False,False,False,True])
        self.assertEqual(remap(np.array([8,3,10,9,-1]),np.array([9,8])).tolist(),[1,-2,-2,0,-1])

    def test_no_tradeoffs(self):
        y=np.array([0,1,2,-2,-1])
        mask=np.array([True,False,False,False,False])
        a=np.array([0,1,0,1,0])
        p=dict(adaptive=a,bp=a.copy())
        for i in (2,3,4):
            val=np.array([.9,.8,.7,.6,.5])
            val[i]=.8
            self.assertIsNone(calibrate(y,p,mask,val)["cut"])
        val=np.array([.9,.8,.7,.6,.5])
        self.assertEqual(calibrate(y,p,mask,val)["cut"],.8)
        p["bp"][1]=2
        self.assertIsNone(calibrate(y,p,mask,val)["cut"])
        with self.assertRaises(ValueError):
            calibrate(y,p,mask,val*np.nan)
        with self.assertRaises(ValueError):
            calibrate(abs(y),p,mask,val)

    def test_exhaustive(self):
        r=np.random.default_rng(528)
        improvements=0
        for i in range(300):
            y=np.r_[r.integers(-2,3,18),0,-2,-1]
            p={k:r.integers(0,3,len(y)) for k in ("adaptive","bp")}
            base=r.random(len(y))<.52
            score=r.integers(-6,7,len(y))*.25
            rows=indicators(y,p)
            ref=counts(rows,base)
            allowed=[]
            for t in set(score):
                result=counts(rows,score>=t)
                d=change(ref,result)
                if criterion(d):
                    a,b=d["adaptive_hit"],d["bp_hit"]
                    allowed.append((min(a,b),a+b,-result["unknown"],-result["other"],
                                    -result["adaptive_miss"]-result["bp_miss"],t))
            want=max(allowed)[-1] if allowed else None
            test=calibrate(y,p,base,score)
            self.assertEqual(test["cut"],want)
            self.assertEqual(test["selected"],counts(rows,base if want is None else score>=want))
            improvements+=bool(allowed)
        self.assertGreater(improvements,0)

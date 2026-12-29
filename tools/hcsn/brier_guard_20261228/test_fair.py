"""Property checks for the post-hoc attributions. No recordings or checkpoints required."""
import itertools
import math
import unittest
from unittest.mock import patch

import numpy as np

from .fair import bounds,counts,issue,quota,repair,summarize
from .reduced import generate,plain


class TestFair(unittest.TestCase):
    def test_no_future_in_all_streams(self):
        x = np.tile([0,1,1,1,0],5)
        a,flat = generate(x,True)
        changed = x.copy()
        changed[16:] ^= 1
        b,other = generate(changed,True)
        np.testing.assert_array_equal(a[:9],b[:9])
        np.testing.assert_array_equal(flat[:9],other[:9])
        for left,right in zip(bounds(a[:-1],x[8:]),bounds(b[:-1],changed[8:])):
            np.testing.assert_array_equal(left[:9],right[:9])

    def test_external_without_clocks(self):
        x = [1,1,1,0,0,1,1,1]
        with patch(generate.__module__+".clocks",side_effect=AssertionError):
            external,base = generate(x)
        self.assertEqual(external.shape,(1,2))
        np.testing.assert_allclose(next(plain(x)),[.75,.5,.6,.75-.25/128,.75-.25/16,.99])
        self.assertEqual(base[0,0],6.5/9)
        self.assertEqual(base[0,1],4.5/6)
        self.assertEqual(base[0,2],external[0,1])

    def test_one_or_identical(self):
        for k in (1,2,6):
            v = np.array([0.,.5,.92,1.])
            p = np.repeat(v[:,None],k,axis=1)
            _,lo,hi = bounds(p,np.array([0,1,1,0]))
            np.testing.assert_array_equal(lo,v)
            np.testing.assert_array_equal(hi,v)

    def test_direct_enumeration(self):
        p = np.array([[0.,1.],[.4,.8],[.5,.1],[1.,0.]])
        for bits in itertools.product([0,1],repeat=4):
            y = np.array(bits)
            g,lo,hi = bounds(p,y)
            for t in range(len(y)):
                w = np.exp(-2*((p[:t]-y[:t,None])**2).sum(axis=0))
                for b in (0,1):
                    check = -.5*math.log(float(w@np.exp(-2*(p[t]-b)**2)/w.sum()))
                    self.assertAlmostEqual(float(g[t,b]),check,places=13)
            for q in (lo,hi,.5*(1+g[:,0]-g[:,1])):
                extra,worst = quota(p,y,g,2,q)
                self.assertLess(extra,1.e-14)
                self.assertLessEqual(worst,.5*math.log(2)+1.e-13)
        with self.assertRaises(ValueError):
            bounds(p,np.array([0,1,1,2]))

    def test_physical_projection(self):
        x = np.array([[.25,.5,1.],[.2,.72,1.]],np.float32)
        rows = np.array([[0.,1.,.3],[.2,.5,.9]])
        target = np.array([.05,.7])
        wrote = repair(rows,x.astype(float),target)
        self.assertEqual(wrote.dtype,np.float32)
        np.testing.assert_allclose(issue(wrote,x),target,atol=1.e-7,rtol=0)
        null = np.column_stack([x[:,1],-x[:,0],np.zeros(2)])
        np.testing.assert_allclose(((wrote-rows)*null).sum(axis=1),0.,atol=1.e-7)

    def test_macro_and_threshold(self):
        rows = []
        for repo,n,value in (("a",1,0.),("a",2,1.),("b",6,1.)):
            rows.append((repo,True,np.zeros(n),dict(G5_issued=np.full(n,value),flat=np.zeros(n))))
        obj = summarize(rows)
        self.assertEqual(obj["methods"]["G5_issued"]["macro"],.75)
        self.assertAlmostEqual(obj["methods"]["G5_issued"]["pooled"],8/9)
        self.assertEqual(obj["methods"]["flat"]["lower_tied_higher"],[2,0,0])
        self.assertEqual(counts(np.array([0,0,1,1]),np.array([.5,.1,.5,.1])),
                         dict(missed=1,false_alarm=1))


if __name__=="__main__":
    unittest.main()

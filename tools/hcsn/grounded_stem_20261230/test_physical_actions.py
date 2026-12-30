"""Circuit-level checks independent of the captured UI corpus."""
import unittest
import numpy as np
from . import physical_actions as a

class TestActions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prog=a.r.program_for("smoke")
        cls.parent=dict(a.r.assigned(prog,{},None))
        cls.c=prog.config
        cls.original=a.digest(cls.parent,prog)
        cls.w,cls.heads=a.write(cls.parent,cls.c)
        if a.digest(cls.parent,prog)!=cls.original:
            raise AssertionError("parent mutation")

    def test_interval(self):
        scores,err=a.decode(a.BOOK)
        np.testing.assert_array_equal(scores,np.arange(a.LOW,a.HIGH+1))
        self.assertEqual(float(err.max()),0.)
        with self.assertRaises(ValueError):
            a.decode([(a.BOOK[8]+a.BOOK[9])/2])
        with self.assertRaises(ValueError):
            a.decode([np.inf])
        # Linear extrema on discrete input box include nonphysical multi-hot rows.
        vals=a.NORMS*a.MATRIX
        self.assertGreaterEqual(np.minimum(0,vals).sum(1).min(),a.LOW)
        self.assertLessEqual(np.maximum(0,vals).sum(1).max(),a.HIGH)

    def test_bad_events(self):
        for key in ["point","android"]:
            n=14 if key=="android" else 18
            for row in ([0]*(n+1),[2]*n,[0.] * n,[-1]*n):
                with self.assertRaises(ValueError):
                    a.event(key,row)

    def test_neural_carriers(self):
        rng=np.random.default_rng(473052)
        keys=[]
        for i,role in enumerate(a.ROLES):
            n=14 if role=="android" else 18
            for _ in range(80):
                v=rng.integers(0,1+a.NORMS[i,:n].astype(int))
                keys.append((role,tuple(map(int,v))))
        values,info=a.forward(self.w,self.heads,self.c,keys)
        self.assertEqual(info["mismatch"],0)
        # Later layers cannot inject a score with the first out rows suppressed.
        w=dict(self.w)
        name="blocks.0.out.weight"
        w[name]=w[name].copy()
        w[name][-a.J:]=0
        z=np.stack([a.event(*k) for k in keys[::7]])
        h=a.dense_history(w,self.c,z[:,None])[:,0]@self.heads.T
        self.assertTrue((h==0).all())
        with self.assertRaises(ValueError):
            a.decode(h)

if __name__=="__main__":
    unittest.main()

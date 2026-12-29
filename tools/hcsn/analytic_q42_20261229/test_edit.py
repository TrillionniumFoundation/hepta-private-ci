import json
import random
import tempfile
import unittest
from fractions import Fraction as R
from pathlib import Path
import numpy as np
from .evaluate import Native,exact,project
from .plan import nearest,Q,N,PUB,sha


class TestSpectrum(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.d.cleanup)
        cls.h=Native(cls.d.name)
        cls.pin=json.loads((PUB/"LOCK.json").read_bytes())
        cls.w=cls.pin["base"]

    def test_edit(self):
        v=self.h.apply(self.w,self.pin["delta"])
        self.assertEqual(v,self.pin["coefficients"])
        self.assertEqual(self.h.apply(v,[-x for x in self.pin["delta"]]),self.w)

    def test_invalid_delta(self):
        orig=self.w.copy()
        for delta in ([1]*N,[-Q]+[0]*(N-1),[-1]*(N-1),[True]*N,[float(0)]*N,[Q+1]+[0]*(N-1)):
            self.assertRaises(ValueError,self.h.apply,self.w,delta)
            self.assertEqual(self.w,orig)

    def test_short(self):
        w=self.w
        for n in range(32):
            self.assertEqual(self.h.raw(w,w,n)[0],1)
        for n in range(N):
            self.assertEqual(self.h.raw(w[:n],w)[0],1)
            self.assertEqual(self.h.raw(w,w[:n])[0],1)

    def test_bad_or_partial(self):
        for i in (0,1,74,N-1):
            z=self.w.copy()
            z[i]+=1
            self.assertEqual(self.h.raw(z,self.w)[0],3)
            for value in (0,Q+1,2**64-1):
                z[i]=value
                self.assertEqual(self.h.raw(z,self.w)[0],2)
                if value:
                    self.assertEqual(self.h.raw(self.w,z)[0],2)

    def test_edges(self):
        v=[1]*(N-1)+[Q-N+1]
        for w in (v,self.w,self.pin["coefficients"]):
            r=self.h.run(w,[[Q]*N,[0]*N])
            self.assertTrue(np.array_equal(r,[[1.,0.],[1.,0.]]))

    def test_halves(self):
        w=[Q//2]+[1]*(N-2)+[Q//2-N+2]
        for a in [0,1,17,101,124,4095,Q//2-1]:
            x=[2*a+1]+[0]*(N-1)
            z=self.h.run(w,[x])
            self.assertEqual(z[1,0]*Q,round(R(2*a+1,2)))
            self.assertEqual(exact((2*a+1)*Q//2),round(R(2*a+1,2)))

    def test_all_locations(self):
        # Indicator rows recover the entire installed coefficient array.
        for i in range(9):
            w=project(self.w,self.pin["coefficients"],i)
            out=self.h.run(w,np.eye(N,dtype="<u8")*Q)
            self.assertTrue(np.array_equal(out[1]*Q,w))

    def test_garbage_free(self):
        rng=random.Random(319)
        v=[[rng.randrange(Q+1) for _ in range(N)] for _ in range(256)]
        self.h.run(self.w,v)

    def test_negative_reject(self):
        self.assertRaises(ValueError,nearest,[0.0]*N)

    def test_equal_weights(self):
        w=[1/N]*N
        a,r=nearest(w)
        self.assertLessEqual(R(r),R(1,2))
        self.assertEqual(sum(a),Q)

    def test_high_step(self):
        v=self.h.apply(self.w,[Q-N+1-self.w[0]]+[1-z for z in self.w[1:]])
        self.assertEqual(v[0],Q-N+1)
        self.assertEqual(self.h.raw(v,[Q]*N)[1],(0,0,Q,Q))


if __name__=="__main__":
    unittest.main()

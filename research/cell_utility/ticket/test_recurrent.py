from itertools import product
from unittest import TestCase
import numpy as np

from .recurrent import (prepare,history,loop,teacher,compare,combine,weights,matrices,
                        K,FIRST,DIRECT)


class Recurrent(TestCase):
    def test_state(self):
        y = np.array([0,8,1,2,0,9,4,3])
        o = np.array([0,4,6,7,8])
        p,s = history(y,o)
        self.assertEqual(p.tolist(),[10,0,8,1,10,0,10,10])
        self.assertEqual(s.tolist(),[False,False,True,True,False,False,False,False])
        x = np.ones((8,33))
        a,z = prepare(x,p,s,"joint")
        b,w = prepare(x,p,s,"masked")
        np.testing.assert_array_equal(a,b)
        self.assertEqual((z[2,8],w[2,8],w[2,0]),(1,0,1))
        self.assertFalse(np.any(a[:,FIRST:K+1]))

    def test_exhaust(self):
        # Scores depend on state and previous prediction. Compare every possible
        # reference trajectory over a restricted alphabet, including wrong branches.
        x = np.zeros((4,33))
        x[:,-1] = 1
        o = np.array([0,3,4])
        b = np.zeros((33,1))
        w = np.zeros((35,K))
        w[-1,8] = 1
        w[9,2] = 6
        w[-2,3] = 5
        model = (b,w)
        out = loop(model,"joint",x,o)
        self.assertEqual(out.tolist(),[8,2,3,8])
        for row in product((2,3,8,9),repeat=4):
            data = x,np.array(row),o
            compare(data,teacher(model,"joint",data),out)
        x[1,1] = 1
        with self.assertRaises(ValueError):
            loop(model,"joint",x,o)

    def test_merges(self):
        rng = np.random.default_rng(556)
        b = rng.normal(size=(33,9))
        for k in DIRECT:
            parts = []
            for n in (9,6,3):
                x = rng.integers(-2,3,size=(n,33))
                x[:,:K+1] = 0
                y = rng.integers(K,size=n)
                y[0] = 9
                parts.append(matrices((x,y,np.array([0,n])),b,k))
            f,r = [weights(combine(group)) for group in (parts,parts[::-1])]
            for a,c in zip(f,r,strict=True):
                np.testing.assert_array_equal(a,c)

    def test_canonical_export(self):
        import json
        from unittest.mock import patch
        from . import recurrent as r
        with patch.object(r,"collect",return_value=(None,None)), \
             patch.object(r,"run",return_value=({},{})):
            a,b = r.experiment(None)
        self.assertEqual(set(json.loads(json.dumps(b,sort_keys=True))),{"shared","41","83","127"})
        self.assertEqual(len(json.loads(json.dumps(a,sort_keys=True))),3)

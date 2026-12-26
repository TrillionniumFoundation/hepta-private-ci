from unittest import TestCase
from fractions import Fraction
import numpy as np
import struct
from .node import envelope,extract,unpack,check,handle,partial,solve,nearest,Q,U,D,K,pack
from .stage import vector
from .fit import ridge


class Arithmetic(TestCase):
    def test_sign(self):
        for j in range(-12,13):
            for i in range(1,7):
                self.assertEqual(nearest(j,i),round(Fraction(j,i)))

    def test_add(self):
        rng=np.random.default_rng(22)
        z=rng.integers(-Q,Q+1,size=(110,D))
        z[:,-1]=Q
        y=rng.integers(0,K,size=len(z))
        payload=b"".join(struct.pack("<49hB",*x,t) for x,t in zip(z,y))
        raw=partial(payload)
        self.assertEqual(vector(z.astype(float),y),raw)
        v=unpack(raw)
        self.assertEqual(check(v),110)
        computed=np.asarray(solve(v)).T/U
        x=z/Q
        expected=ridge(x.T@x,x.T@np.eye(K)[y])
        np.testing.assert_allclose(expected,computed,rtol=0,atol=.5/U)
        with self.assertRaises(ValueError):
            extract(envelope("a",raw),"b")
        with self.assertRaises(ValueError):
            unpack(pack(list(v[:-1])+[v[-1]-1]))

    def test_singular_features(self):
        v=unpack(partial(struct.pack("<49hB",*([Q]*D),0)))
        w=solve(v)
        self.assertEqual(w[0],tuple([0]*48+[U]))
        self.assertTrue(all(set(i)=={0} for i in w[1:]))

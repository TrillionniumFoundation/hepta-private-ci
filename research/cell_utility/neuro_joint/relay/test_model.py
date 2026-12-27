from unittest import TestCase

import numpy as np

from .graph import BASE, D, components, enumerate_partitions, proposal, relabel, ring, sizes
from .model import BYTES, SLOTS, bce, forward, gradient, initialize


class NumericTests(TestCase):
    def test_derivatives(self):
        rng = np.random.default_rng(11)
        x = rng.normal(size=(7,320))
        y = np.array([1.,1.,0.,0.,0.,1.,0.])
        for g,parallel in ((None,False),(ring(BASE),False),(ring(BASE),True),
                           (BASE^1,False)):
            p = initialize(7,1,g is None,np.float64)
            logits,tape = forward(p,x,g,parallel)
            d = gradient(p,tape,logits,y)
            self.assertEqual(sum(v.size for v in d.values()),SLOTS)
            for k,v in p.items():
                direction = rng.normal(size=v.shape)
                original = v.copy()
                h = 1e-6
                v[...] = original+h*direction
                plus = bce(forward(p,x,g,parallel)[0],y)
                v[...] = original-h*direction
                minus = bce(forward(p,x,g,parallel)[0],y)
                v[...] = original
                self.assertAlmostEqual(np.sum(direction*d[k]),(plus-minus)/(2*h),places=7)

    def test_receptive_set_and_payload(self):
        g = ring(np.array([7,1,0,6,3,4,2,5]))
        p = initialize(3,2)
        x = np.zeros((1,320),dtype=np.float32)
        for parallel in (False,True):
            for i in range(D):
                x.fill(0)
                x[0,i] = 1.
                logits,tape = forward(p,x,g,parallel,serialized=True)
                np.testing.assert_array_equal(logits,forward(p,x,g,parallel)[0])
                present = (tape[5]!=0).any(axis=(1,2))
                np.testing.assert_array_equal(present,(BASE==i)|(g==i)|(g[g]==i))
                self.assertEqual(BYTES,tape[2].nbytes+tape[4].nbytes)
                _,altered = forward(p,x,g,parallel,drop=i)
                np.testing.assert_array_equal((altered[5]!=0).any(axis=(1,2)),BASE==i)

    def test_graph_properties(self):
        rng = np.random.default_rng(15)
        for mode in ("ring","free"):
            g = ring(BASE)
            count = set()
            for j in range(100):
                g = proposal(g,mode,rng)
                self.assertEqual(set(g),set(BASE))
                self.assertFalse((g==BASE).any())
                count.add(len(components(g)))
                ref = relabel(g,j,1)
                self.assertTrue((ref!=g).all())
                self.assertEqual(sizes(g),sizes(ref))
            self.assertEqual(count=={1},mode=="ring")
        tally = enumerate_partitions()
        self.assertEqual(sum(tally.values()),14833)
        self.assertEqual(tally["8"],5040)

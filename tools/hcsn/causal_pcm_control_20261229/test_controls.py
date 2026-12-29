"""Synthetic math tests. No real audio files required."""
import unittest
from compare import transport,same_output
from spectra import *


class Controls(unittest.TestCase):
    def test_orthogonal(self):
        rng=np.random.default_rng(733)
        x=rng.uniform(-1,1,size=(2,WIDTH))
        for blocks in (1,4,8,16):
            parts=chunks(x,blocks)
            y=fourier(parts)
            np.testing.assert_allclose((y*y).sum(2),(parts*parts).sum(2),rtol=1e-12)
            np.testing.assert_allclose(unfourier(y),parts,atol=1e-12)
            for family in ('dct','fourier'):
                loc,value=best(x,64,blocks,family)
                restored=rebuild(loc,value,family)
                np.testing.assert_allclose(((x-restored)**2).sum(1),
                    (x*x).sum(1)-(value*value).sum((1,2)),rtol=1e-12)

    def test_rate(self):
        rng=np.random.default_rng(739)
        x=rng.uniform(-.5,.5,size=(4,WIDTH))
        x[0]=0.
        for m in (64,128):
            for blocks in (1,4,8,16):
                z=pack24(x,m,blocks)
                self.assertEqual(z.shape,(4,m))
                y=decode24(transport(z),blocks)
                self.assertTrue(np.isfinite(y).all())
                self.assertTrue((y[0]==0).all())
                self.assertTrue(same_output(y,decode24(z,blocks)))
        self.assertRaises(ValueError,transport,np.array([1<<24]))
        self.assertRaises(ValueError,transport,np.array([-1]))

    def test_ties(self):
        x=np.zeros((2,WIDTH))
        i,v=best(x,64)
        np.testing.assert_array_equal(i[:,0],np.tile(np.arange(64),(2,1)))
        j,w=bypass(i,v)
        self.assertTrue(np.array_equal(i,j))
        self.assertLess(abs(w).max(),1e-6)
        self.assertFalse(same_output(np.array([0.]),np.array([-0.])))


if __name__=='__main__':
    unittest.main()

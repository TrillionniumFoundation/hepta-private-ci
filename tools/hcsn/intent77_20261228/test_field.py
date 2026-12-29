import unittest
import numpy as np
from .field import design,apply,physical,directly,paired,features,trunk,basis,ROWS
from .evaluate import stats


class EditTest(unittest.TestCase):
    def test_bounded(self):
        x=features(['', 'pending transfer and card', 'where is the replacement', 'stolen phone'])
        np.testing.assert_allclose((x*x).sum(axis=1),75)
        a,b=directly(x)
        self.assertLessEqual(float(abs(a).max()),1.)
        self.assertTrue((b>=-2.5).all() and (b<=1.5).all())
        np.testing.assert_array_equal(a[:,:,0],-a[:,:,1])

    def test_probe(self):
        c=basis(1024)
        model=trunk('0.1B',c,np.zeros((4,1024),'<f4'))
        patch,counts=design('0.1B',model,c)
        self.assertEqual(len(set(ROWS)),154)
        self.assertLess(counts['time']['max_protected_projection'],1.e-5)
        apply(model,patch)
        x=features(['card stolen','transfer pending','where', ''])
        np.testing.assert_allclose(paired(*physical(x,c,model)),paired(*directly(x)),atol=1.e-4)

    def test_tie(self):
        v=stats(np.arange(77),np.zeros((77,77)))
        self.assertEqual((v['correct'],v['ties'],v['accepted']),(1,77,0))

"""Conformance and rejected layouts for numerical V2 subrecords."""
import unittest

import numpy as np

if __package__:
    from .convert import coefficients,decode,encode,evaluate,predict,reference
else:
    from convert import coefficients,decode,encode,evaluate,predict,reference


class Tests(unittest.TestCase):
    def test_roundtrip(self):
        w = np.array([[[.5,-.5],[1.,0.]]])
        raw = encode(w)
        self.assertEqual(raw.hex(),'3fe0000000000000bfe00000000000003ff00000000000000000000000000000')
        np.testing.assert_array_equal(decode(raw,1,2,2),w)
        for invalid in [raw+b' ',raw[:-1],bytes(8),np.full((4,),np.inf,dtype='>f8').tobytes()]:
            with self.assertRaises(ValueError):
                decode(invalid,1,2,2)

    def test_contract(self):
        for shape in [(1,3,1),(1,1,257),(1,0,2),(0,3,2),(1,4097,2)]:
            with self.assertRaises(ValueError):
                encode(np.zeros(shape))
        for x in [np.zeros((1,2)),np.full((2,3),np.nan)]:
            with self.assertRaises(ValueError):
                evaluate(np.zeros((2,3,2)),x)
        with self.assertRaises(ValueError):
            coefficients(np.ones((1,3)),np.array([[.1,.2]]))

    def test_counterfactual(self):
        # Assemble coefficients at one point, then use different inputs.
        rng = np.random.default_rng(9747)
        weights = rng.uniform([0.,-.25,-.25],[1.,.25,.25],size=(4096,3)).astype('<f4').astype(float)
        x = rng.uniform(-2.,2.,size=(len(weights),2)).astype('<f4').astype(float)
        blocks = coefficients(weights,np.zeros_like(x))
        records = {k:decode(encode(w),*w.shape) for k,w in blocks.items()}
        outputs,count = predict(records,x,verify=True)
        expected,_ = reference(weights,x)
        self.assertEqual(count,41*len(x))
        self.assertEqual(expected.tobytes(),outputs['three'][:,0].astype('<f4').tobytes())
        self.assertGreater(np.sum(outputs['direct'][:,0]!=expected),0)
        self.assertLess(np.max(np.abs(outputs['three'].sum(axis=1)-1.)),1.e-7)

    def test_permutation(self):
        weights = np.array([[.125,.25,.5]])
        x = np.array([[1.,.5]])
        output,count = predict(coefficients(weights,x),x,verify=True)
        for y in output.values():
            np.testing.assert_array_equal(y,[[.625,.375]])
        self.assertEqual(count,41)


if __name__=='__main__':
    unittest.main()

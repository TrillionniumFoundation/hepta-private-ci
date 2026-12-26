"""No model downloads required."""
import unittest
from copy import deepcopy
import numpy as np
if __package__:
    from . import symmetry as s
else:
    import symmetry as s


class SymmetryTests(unittest.TestCase):
    def setUp(self):
        r=np.random.default_rng(73)
        a,b,q,c=(r.normal(size=t) for t in ((7,5),(7,),(4,7),(4,)))
        self.net={k:v.tolist() for k,v in zip(("w1","b1","w2","b2"),(a,b,q,c))}
        self.p=r.permutation(7)
        self.s=r.choice([-1,1],7)
        self.target=s.transform(self.net,self.p,self.s)

    def test_match_and_transfer(self):
        p,t=s.recover(self.net,self.target)
        np.testing.assert_array_equal(p,self.p)
        np.testing.assert_array_equal(t,self.s)
        x=np.arange(5.)
        def infer(net,delta):
            a,b,w,c=s.arrays(net)
            return (w[:3]+delta[:,:-1])@np.tanh(a@x+b)+c[:3]+delta[:,-1]
        delta=np.arange(24).reshape(3,8)*.05
        np.testing.assert_allclose(infer(self.net,delta),
                                   infer(self.target,s.transport(delta,p,t)),atol=1e-12)
        self.assertFalse(np.allclose(infer(self.net,delta), infer(self.target,delta)))
        delta[:,:-1]=0.
        np.testing.assert_array_equal(delta,s.transport(delta,p,t))

    def test_invalid_controls_and_duplicate(self):
        self.assertEqual(len(list(s.probes({"network":self.net}, self.p,self.s))),4)
        model=deepcopy(self.net)
        model["w1"][1]=[-x for x in model["w1"][0]]
        model["b1"][1]=-model["b1"][0]
        with self.assertRaises(ValueError):
            s.recover(model,model)
        with self.assertRaises(ValueError):
            s.recover_parent({"network":self.net,"phase":1},{"network":self.target,"phase":0})
        with self.assertRaises(ValueError):
            s.transform(model,[0]*7,self.s)

    def test_preserved_shape_is_not_enough(self):
        bad=deepcopy(self.target)
        bad["w2"][0][0]+=1e-5
        with self.assertRaises(ValueError):
            s.recover(self.net,bad)


if __name__=="__main__":
    unittest.main()

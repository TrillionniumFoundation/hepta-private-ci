from unittest import TestCase
import numpy as np
from .previous import add_context,MODES
from .stack import design


class Causal(TestCase):
    def test_no_future(self):
        def build(tail):
            v = np.array([[0.,1.],[0.,2.],[0.,3.],[0.,4.],[0.,5.],[0.,tail]])
            return dict(sizes=np.array([2,4]),signal=(v,v,v,np.arange(6)))
        for name in MODES:
            d = add_context(build(6.),name)
            alt = add_context(build(-98.),name)
            for a,b in zip(d["signal"],alt["signal"],strict=True):
                np.testing.assert_equal(a[:-1],b[:-1])
            past = d["signal"][4][:,1]
            np.testing.assert_equal(past,[0,1,0,3,3,3] if name=="first" else [0,1,0,3,4,5])
            np.testing.assert_equal(d["signal"][-1][[0,2]],[7,7])
            w = ((None,np.zeros((16,4,2)),np.zeros((16,4,2)),None),np.zeros((3,4,2)))
            state = (np.arange(6),np.zeros(6,int),np.zeros(6,int),np.zeros(6,int),"main")
            x = design(w,d["signal"][:4],*state)
            z = d["transform"](w,d["signal"],*state)
            np.testing.assert_equal(z[:,:-1][:,:x.shape[1]-1],x[:,:-1])
            np.testing.assert_equal(z[:,-1],1.)
            self.assertEqual(z.shape[1]-x.shape[1],dict(words=10,length=56).get(name,66))

import unittest
import numpy as np
from .repair import replace,context,changes


class Repairs(unittest.TestCase):
    def test_anchor(self):
        x = np.arange(8).reshape(4,2)
        a,s = context(x,np.array([1,1,4,4]),np.array([True,False,False,False]))
        self.assertEqual(s.tolist(),[0,0,-1,-1])
        self.assertEqual(a[3].tolist(),[6,7,0,0,6,7,0])
        self.assertEqual(a[1].tolist(),[2,3,0,1,2,2,1])

    def test_strict_gain(self):
        steps = np.array([0,0,1,1,2,2,3,3,4,4,4])
        base = np.array([1,0,1,0,0,0,1,0,1,0,0],bool)
        gain = np.array([0,-1,0,1,0,0,0,1,0,1,1])
        p = np.array([.5,.8,.5,.6,.7,.7,.5,.5,.1,.8,.8])
        self.assertEqual(np.flatnonzero(replace(p,gain,steps,base,True)).tolist(),[0,3,6,8])
        self.assertEqual(np.flatnonzero(replace(p,gain,steps,base,False)).tolist(),[1,3,6,8])
        p[4] = .9
        self.assertEqual(np.flatnonzero(replace(p,gain,steps,base,True)).tolist(),[0,3,4,6,8])

    def test_replacement_accounting(self):
        y = np.array([[True],[False],[False],[True]])
        s = np.array([0,0,1,1])
        old = np.array([1,0,1,0],bool)
        c = changes(~old,old,y,s,np.zeros(4,int),np.ones(1,bool))
        self.assertEqual(c,dict(rescued=1,lost=1,extra_errors=1,avoided_errors=1,
                               both_accepted=2,unchanged=0))

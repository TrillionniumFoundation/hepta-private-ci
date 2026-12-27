"""Coarse recovery, negative controls and equal-distance ties."""
import unittest
import numpy as np

from .policy import guarded, snapshot


class Policy(unittest.TestCase):
    def setUp(self):
        self.example=np.array([[1,2,3,4,5,6,0],[7,8,9,10,11,12,1]],dtype=np.uint8)
        self.prompts=np.array([[0]*6,[1,2,0,0,0,0],[0]*6],dtype=np.uint8)
        self.queries=np.array([3,1,288])
        self.inverse=np.arange(3)
        self.exact={1:1,7:2}
        self.map={1:0,7:0}

    def test_tie_and_role(self):
        a,f,c=snapshot(self.example,self.prompts,self.queries,self.inverse,self.map,self.exact)
        self.assertEqual(a.astype(int).tolist(),[[0,0,0,1,0,1],[1]*6,[0]*6])
        self.assertEqual(f.tolist(),[False,True,False])
        self.assertEqual(c.tolist(),[True,False,False])

    def test_mapping_denied(self):
        x,f,c=snapshot(self.example,self.prompts,self.queries,self.inverse,None,None)
        self.assertEqual(x.astype(int).tolist(),[[0]*6,[1]*6,[0]*6])
        result,_=guarded(None,self.prompts,None,None,None,None)
        self.assertTrue((result==2).all())

    def test_unknown_can_veto(self):
        z,prior=guarded(self.example[:1],self.prompts,self.queries,self.inverse,
                        self.example[1:,:6],self.map,permission=True)
        self.assertEqual(z.tolist(),[2,1,0])
        self.assertEqual(prior.tolist(),[0,1,0])

    def test_definite_new_alert(self):
        z,prior=guarded(self.example[:1],self.prompts,self.queries,self.inverse,
                        self.example[1:,:6],{1:0,7:36},permission=True)
        self.assertEqual(z.tolist(),[1,1,2])
        self.assertEqual(prior.tolist(),[0,1,0])

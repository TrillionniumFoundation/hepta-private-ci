from unittest import TestCase

import numpy as np

from ....corpus import Corpus
from ....model import initialize
from ...tree import limits,parts
from ..adapt import assignment,star
from .update import DIM,estimate,execute,features,moment,pack,unpack


class Compact(TestCase):
    def setUp(self):
        rng = np.random.default_rng(881)
        ids = np.arange(320)//5
        self.data = Corpus(rng.normal(size=(320,320)).astype(np.float32),
                           rng.integers(0,2,320).astype(np.float32),ids,np.arange(64)%2,
                           np.array([]),{})
        self.p = initialize(17,2,True,dtype=np.float64)
        self.hi = limits(parts(self.data.x.astype(float),self.p)[1])

    def test_wire(self):
        code = pack(np.array([[200.,-200.,1.5,-1.5,0.]]),np.ones(5))
        self.assertEqual(len(code),5)
        np.testing.assert_array_equal(unpack(code,1,np.ones(5)),[[127,-127,2,-2,0]])
        for raw in (code[:-1],code[:4]+bytes([128])):
            with self.assertRaises(ValueError):
                unpack(raw,1,np.ones(5))

    def test_legacy(self):
        a,q,_,_ = star(self.data.x,self.p,self.hi,"pair")
        x,v = features(self.data.x,self.p,self.hi,"paired")
        np.testing.assert_array_equal(a,x)
        np.testing.assert_array_equal(q,v)
        z,_ = features(self.data.x,self.p,self.hi,"diagonal")
        diagonal = a[:,41:].reshape(len(q),8,5,5).diagonal(axis1=2,axis2=3).reshape(len(q),40)
        np.testing.assert_array_equal(z[:,41:],diagonal)

    def test_remove(self):
        batches = assignment(self.data)
        kept = np.concatenate(batches[:3]+batches[4:])
        for mode,size in DIM.items():
            state,_ = execute(self.data,batches,self.p,self.hi,mode)
            z,q = features(self.data.x[kept],self.p,self.hi,mode)
            b = self.data.y[kept]-q
            direct = np.linalg.solve(z.T@z+4*np.eye(size),z.T@b)
            np.testing.assert_allclose(estimate(moment(z,b)),direct,rtol=0.,atol=1e-12)
            np.testing.assert_allclose(state["removed"],direct,rtol=0.,atol=1e-12)

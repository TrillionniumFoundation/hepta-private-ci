"""Numerical and refusal controls requiring no checkpoint files."""
import unittest

import numpy as np

from .archive import read
from .engine import PINS,dct_modes,permutations,permuted
from .margin import ambiguous,deferrals
from ..direct_stem_20261227.program import dct_basis


class StructuredCases(unittest.TestCase):
    def test_cyclic_factor(self):
        rng = np.random.default_rng(10498)
        d = 64
        c = dct_basis(d)
        x = rng.normal(size=(2,3,d))
        for j in (0,1,9,27,37):
            got = permuted(x,permutations(d,j))
            r = np.arange(d)[:,None]
            q = np.arange(d)[None,:]
            for k,(a,b) in enumerate(((17*j+1,31*j+3),(29*j+5,11*j),(37*j+7,23*j+9))):
                w = c[(r+a)%d, ((d-1-q if k==1 else q)+b)%d]
                np.testing.assert_allclose(got[...,k,:],x@w.T,rtol=1.e-12,atol=1.e-12)

    def test_addresses(self):
        keys = np.array([0,1,4,23])
        c = dct_basis(64)
        actual = dct_modes(64,keys)
        expected = (np.sqrt(12*64)/8*c[:,40+keys].T).astype("<f4")
        np.testing.assert_array_equal(actual,expected)
        for bad in (np.array([24]),np.array([-1]),np.array([0.]),np.array([]),np.array([[1]])):
            with self.assertRaises(ValueError):
                dct_modes(64,bad)

    def test_sixty_four_bit_equality(self):
        # Folding is algebraic before execution rounding, not an identity for ordered F32 sums.
        a = np.array([[1.,1.],[1.,0.]],dtype="f4")
        w = np.array([[1.,-1.]],dtype="f4")
        x = np.array([1.,2.**-25],dtype="f4")
        self.assertEqual((w@(a@x)).item(),0.)
        self.assertEqual(((w@a)@x).item(),2.**-25)
        self.assertEqual((w.astype(float)@(a.astype(float)@x)).item(),2.**-25)

    def test_pins(self):
        size = next(iter(PINS))
        from .archive import SCHEMA
        pin = dict(size=size,schema=SCHEMA,parent=PINS[size]["parent"],edit=PINS[size]["manifest"],
                   artifact_sha256="0"*64)
        for key, local in [(size,True),(size,1),("bad",True)]:
            with self.assertRaises(ValueError):
                read(b"changed",key,local,pin)

    def test_no_authority(self):
        logits = np.array([[1.,.4,.2,.1],[1.,.8,.2,.2],[0.,0.,0.,0.]])
        legal = np.array([[True,True,False,False],[False,True,True,True],[False]*4])
        verify = np.where(legal,1.,-1.)
        self.assertEqual(deferrals(logits,verify,legal).tolist(),[False]*3)
        verify[0,0] = .000001
        self.assertEqual(deferrals(logits,verify,legal).tolist(),[True,False,False])
        logits[1,1] = .200001
        self.assertEqual(deferrals(logits,verify,legal).tolist(),[True,True,False])
        with self.assertRaises(ValueError):
            deferrals(logits,verify,legal.astype(float))

    def test_threshold_cases(self):
        y = np.array([[0.,1.,2.,3.],[1.e-6,1.,2.,3.],[-1.,1.,2.,3.]])
        eligibility = np.array([[True,False,False,False]]*3)
        self.assertEqual(ambiguous(y,eligibility,2.e-5).tolist(),[True,True,False])
        for t in (-.1,np.nan,np.inf):
            with self.assertRaises(ValueError):
                ambiguous(y,eligibility,t)
        y[2,1] = np.nan
        with self.assertRaises(ValueError):
            ambiguous(y,eligibility,0.)

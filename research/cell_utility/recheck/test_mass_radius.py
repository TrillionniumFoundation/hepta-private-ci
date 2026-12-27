from unittest import TestCase
import numpy as np
from .mass_radius import DEN,MAX,certify,old,pairs,mask,rows,tighter,multiply


class Certificate(TestCase):
    def setUp(self):
        self.e = np.zeros((1,64,64),dtype="i8")
        self.n = np.array([0],dtype="i8")

    def test_negative_eigenvalue_requires_both_signs(self):
        self.e[0,1,1] = -43
        self.assertEqual(certify(self.e,self.n,[self.e*0]*2)[0],43)
        self.e *= -1
        self.assertEqual(certify(self.e,self.n,[self.e*0]*2)[0],43)

    def test_nontriangular_proposal(self):
        self.e[0,2,3] = self.e[0,3,2] = 9
        l = self.e*0
        l[0,2,3] = DEN+1
        self.assertEqual(certify(self.e,self.n,[l,l])[0],11)

    def test_rank_one(self):
        self.e[:] = -7
        self.assertEqual(old(self.e)[0],448)
        self.assertEqual(tighter(self.e)[1][0],448)

    def test_overflow(self):
        with self.assertRaises(ValueError):
            certify(self.e,self.n,[self.e+MAX]*2)
        with self.assertRaises(ValueError):
            multiply(self.e+MAX,self.e-1)
        with self.assertRaises(ValueError):
            certify(self.e,self.n+MAX,[self.e]*2)

    def test_asymmetry(self):
        self.e[0,0,1] = 1
        with self.assertRaises(ValueError):
            old(self.e)

    def test_exact_ties_and_endpoint_equality(self):
        a = np.zeros((1,60),dtype="i8")
        g = np.array([[1]],dtype="i8")
        r = np.zeros((60,60),dtype="i8")
        a[0,[0,59]] = 1
        r[0,2] = r[2,0] = 1
        m = mask(a,g,np.ones(60,dtype="i8"))
        self.assertEqual(np.flatnonzero(pairs(a,g,m,r,False)).tolist(),[0,2,59])
        k = pairs(a,g,m,r,True)
        self.assertEqual(np.flatnonzero(k).tolist(),[0,59])
        self.assertEqual(rows(k).tolist(),[[True,False,False,True]])

    def test_random_integer_quadratics(self):
        gen = np.random.default_rng(7713)
        m = gen.integers(-300,301,size=(12,64,64))
        a = m+m.transpose(0,2,1)
        _,r,_ = tighter(a)
        x = gen.integers(-124,125,size=(384,64))
        for y,v in zip(a,r,strict=True):
            self.assertTrue(np.all(abs(((x@y)*x).sum(1))<=v*(x*x).sum(1)))

from dataclasses import replace
from unittest import TestCase

import numpy as np

from pooled_compact import assemble,contrasts,local,rebuild,solve
from pooled_edit import fit
from wide_edit import unit


class Compact(TestCase):
    def setUp(self):
        self.rng=np.random.default_rng(45)
        self.p=unit(self.rng.normal(size=(5,13)))
        self.x=self.rng.normal(size=(19,13))
        self.y=self.rng.integers(0,4,len(self.x))
        self.param=("within",1.,.5)
        self.w=np.arange(len(self.x))%4

    def test_contrasts(self):
        for n in (0,1,4,19):
            u=self.x[:n]
            c=contrasts(u)
            e=u-u.mean(0) if n else u
            np.testing.assert_allclose(c.T@c,e.T@e,atol=1e-13)
            self.assertEqual(c.shape,(max(n-1,0),13))

    def test_both_spaces(self):
        for n in (0,1,12,13,14,19):
            e=self.x[:n]
            a=solve(e,self.p,.25)
            np.testing.assert_allclose(a@(e.T@e+.25*np.eye(13)),self.p,atol=1e-12)

    def test_fixed_and_recalibrated(self):
        for cohort in ([0,1,2,3],[3,0],[0],[2,1,3]):
            for origin in (None,np.zeros(13)):
                got,mu,blocks=rebuild(self.x,self.y,self.p,self.w,cohort,self.param,origin)
                keep=np.isin(self.w,cohort)
                u,p=unit(self.x[keep]-mu),unit(self.p-mu)
                ref=fit(u,self.y[keep],p,self.param)
                direct=local(u,self.y[keep],p,self.param)
                perm=assemble(blocks[::-1],cohort,p,mu,self.param)
                np.testing.assert_array_equal(got.weight,perm.weight)
                for a in (got,direct):
                    np.testing.assert_allclose(a.weight,ref.weight,atol=2e-13)
                    np.testing.assert_array_equal(a.count,ref.count)
                    np.testing.assert_array_equal(a.act(p),ref.act(p))
                self.assertEqual(sum(b.payload_size() for b in blocks),
                                 8*(keep.sum()*13+len(cohort)*5))

    def test_replay_basis_and_shape(self):
        ids=[0,1,2,3]
        _,mu,b=rebuild(self.x,self.y,self.p,self.w,ids,self.param)
        p=unit(self.p-mu)
        with self.assertRaises(ValueError):
            assemble(b,ids,p,mu+1,self.param)
        with self.assertRaises(ValueError):
            assemble(b[:3]+[b[0]],ids,p,mu,self.param)
        with self.assertRaises(ValueError):
            assemble(b[1:],ids,p,mu,self.param)
        bad=replace(b[0],rows=np.zeros((20,13)))
        with self.assertRaises(ValueError):
            assemble([bad,*b[1:]],ids,p,mu,self.param)

    def test_class_spread_only_between_workers(self):
        x=np.vstack([self.x[:3],self.x[3:6]])
        y=np.tile(np.arange(3),2)
        w=np.repeat([0,1],3)
        model,mu,b=rebuild(x,y,self.p,w,[0,1],self.param)
        self.assertTrue(all(not len(block.rows) for block in b))
        u,p=unit(x-mu),unit(self.p-mu)
        ref=fit(u,y,p,self.param)
        np.testing.assert_allclose(model.weight,ref.weight,atol=1e-13)

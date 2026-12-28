import unittest
import numpy as np

from paired_extension import reserve,split
from rival_edit import ANCHORS,MARGINS,RIDGES,factors,fit,select,updates


class Rival(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(22152)
        self.x=np.column_stack([rng.normal(size=(21,63)),np.ones(21)])
        self.y=rng.integers(0,4,21)
        self.p=rng.normal(size=(64,6))*.03

    def test_primal_optimality(self):
        u,v,gap,c=factors(self.x,self.y,self.p)
        self.assertTrue(np.all(c[4:]==0))
        self.assertEqual(np.abs(v).sum(),42)
        for lam in RIDGES:
            for a in ANCHORS:
                ws=updates(u,v,gap,a,lam,MARGINS)
                for w,m in zip(ws,MARGINS,strict=True):
                    err=np.sum((u@w)*v,axis=1)-np.maximum(0,m-gap)
                    grad=u.T@(err[:,None]*v)+lam*(w+a*u.T@(u@w))
                    self.assertLess(np.max(abs(grad)),1.e-11)
                    self.assertLess(np.max(abs(w.sum(axis=1))),1.e-11)

    def test_no_evidence_and_no_gap(self):
        model=fit(self.x[:0],self.y[:0],self.p,(.5,1.,0.,0.))
        np.testing.assert_array_equal(model.w,np.zeros_like(self.p[:-1]))
        p=np.zeros_like(self.p)
        tie=fit(self.x,self.y,p,(0.,1.,1.,0.))
        np.testing.assert_array_equal(tie.w,model.w)

    def test_permutation_and_reconstruction(self):
        data=self.x,self.y,self.p
        a=select(*data,self.x,self.y)
        self.assertEqual(len({tuple(v[:4]) for v in a["grid"]}),90)
        model=fit(*data,a["params"])
        rev=fit(self.x[::-1],self.y[::-1],self.p,a["params"])
        np.testing.assert_allclose(model.w,rev.w,atol=1.e-11)
        self.assertEqual(np.sum(model.act(self.x)[0]==self.y),a["prior"]+a["gain"])
        with self.assertRaises(ValueError):
            fit(self.x,self.y+6,self.p,a["params"])

    def test_reserve(self):
        labels=list(range(150))*100
        train,cal=split(labels)
        selected=reserve(labels,train,cal)
        self.assertEqual(len(selected),len(set(selected)))
        self.assertTrue(set(selected).isdisjoint(train+cal))
        self.assertEqual([labels[i] for i in selected],np.repeat(np.arange(150),20).tolist())


if __name__=="__main__":
    unittest.main()

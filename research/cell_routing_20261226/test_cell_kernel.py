from itertools import permutations
from unittest import TestCase,main
import numpy as np

from cell_kernel import Blocks,KINDS,fit,kernel,normalize,residual,select


class BlockTest(TestCase):
    def setUp(self):
        g=np.random.default_rng(3908)
        self.x=np.column_stack([g.normal(size=(31,63)),np.ones(31)])
        self.x[7]=self.x[4]
        self.y=np.arange(31)%6
        self.p=g.normal(size=(64,60))/20
        self.u=normalize(self.x)
        self.parts=np.array_split(np.arange(31),4)

    def test_psd(self):
        for k in KINDS:
            g=kernel(self.u,self.u,k)
            np.testing.assert_allclose(g.diagonal(),1)
            self.assertGreaterEqual(np.linalg.eigvalsh(g).min(),-1.e-12)

    def test_linear_primal(self):
        m=fit(self.x,self.y,self.p,("linear",.0625,1,.5))
        r=residual(self.x,self.y,self.p,1)
        a=self.u.T@self.u+.0625*np.eye(63)
        h=np.linalg.solve(a,self.u.T@r)
        np.testing.assert_allclose(m.scores(self.x),self.x@self.p+.5*self.u@h,atol=1.e-12)
        np.testing.assert_allclose(r.sum(axis=1),0,atol=1.e-13)

    def test_merge_and_retire(self):
        for k in KINDS:
            for order in permutations(range(4)):
                settings=(k,.0625,16,4.)
                blocks=Blocks(self.x,self.p,settings)
                for i in order:
                    j=self.parts[i]
                    blocks.append(j,self.y[j])
                for i in order:
                    blocks.validate()
                    expect=fit(self.x[blocks.ids],self.y[blocks.ids],self.p,settings)
                    np.testing.assert_allclose(blocks.head().scores(self.x),expect.scores(self.x),atol=1.e-10)
                    blocks.remove(self.parts[i])
                np.testing.assert_array_equal(blocks.head().scores(self.x),self.x@self.p)

    def test_reject(self):
        blocks=Blocks(self.x,self.p,("quadratic",4.,1,.25))
        j=self.parts[0]
        blocks.append(j,self.y[j])
        before=blocks.inv.copy()
        for bad in (np.array([1,1]),j,j.astype(float),np.array([31]),np.array([-1])):
            with self.assertRaises(ValueError):
                blocks.append(bad,self.y[:len(bad)])
        with self.assertRaises(ValueError):
            blocks.remove(self.parts[1])
        with self.assertRaises(ValueError):
            blocks.append(self.parts[1],np.repeat(60,len(self.parts[1])))
        with self.assertRaises(ValueError):
            normalize(np.zeros_like(self.x))
        np.testing.assert_array_equal(blocks.inv,before)

    def test_tie_order(self):
        y=np.zeros_like(self.y)
        result=select(self.x,y,self.p,self.x[:12],y[:12],np.arange(60)%18)
        self.assertEqual(len(result["grid"]),160)
        self.assertEqual(result["full"]["params"],["linear",4.,1,.25])


if __name__=="__main__":
    main()

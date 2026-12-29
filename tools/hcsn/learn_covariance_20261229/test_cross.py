"""Numerical and causal checks on deterministic synthetic streams."""
import unittest
from cross import np,rerun,certificate,compare,axes,solution,seasonal
from check import nonnegative,recover


class Test(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(105)
        self.p=rng.uniform(.1,.9,(95,3,10))
        self.y=rng.uniform(.01,.99,(95,3))
        self.keep=rng.uniform(size=self.y.shape)>.14

    def test_masked_truth(self):
        y=self.y.copy()
        y[~self.keep]=np.nan
        a,w,stamp=rerun(self.p,self.y,self.keep)
        b,v,receipt=rerun(self.p,y,self.keep)
        for k in a:self.assertTrue(np.array_equal(a[k],b[k]))
        self.assertTrue(np.array_equal(w,v))
        self.assertEqual(stamp,receipt)

    def test_reveal(self):
        a,w,_=rerun(self.p,self.y,self.keep)
        future=self.y.copy()
        future[48:]=1-future[48:]
        b,v,_=rerun(self.p,future,self.keep)
        for k in a:self.assertTrue(np.array_equal(a[k][:49],b[k][:49]))
        self.assertTrue(np.array_equal(w[:49],v[:49]))
        self.assertFalse(np.array_equal(w[49:],v[49:]))

    def test_recurrence(self):
        a,w,_=rerun(self.p,self.y,self.keep)
        b,v,_,_=recover(self.p,self.y,self.keep)
        for k in a:self.assertLess(abs(a[k]-b[k]).max(),1e-11)
        self.assertLess(abs(w-v).max(),1e-11)
        count=self.keep.cumsum(axis=0)
        check=count<=64
        self.assertTrue(np.array_equal(a['cov'][check],a['frozen'][check]))
        self.assertFalse(np.array_equal(a['cov'][~check],a['frozen'][~check]))

    def test_face(self):
        a=np.array([[1.,2.],[2.,5.]])
        b=np.array([[5.,2.],[2.,1.]])
        K=np.stack([a,b,np.eye(2)])
        expected=np.array([[1.,0.],[0.,1.],[.5,.5]])
        alt=nonnegative(K)[0]
        self.assertTrue(np.array_equal(alt,expected))
        for s,t in zip(K,expected,strict=True):self.assertTrue(np.array_equal(solution(s),t))
        bad=expected[[1,0,2]]
        with self.assertRaises(ValueError):certificate((K@bad[...,None])[...,0],bad)

    def test_identity(self):
        y=np.full((70,3),.5)
        mask=np.ones(y.shape,bool)
        v=compare(y,y,y,mask)
        self.assertEqual(v['all']['wins'],0)
        self.assertFalse(v['all']['consistent'])
        base=y+.125
        v=compare(y,base,y,mask)
        self.assertTrue(v['all']['consistent'])
        self.assertAlmostEqual(v['all']['quadratic']['mean'],.125**2)
        base[:,0]=y[:,0]
        self.assertFalse(compare(y,base,y,mask)['all']['consistent'])

    def test_indices(self):
        series=[('d,'+str(i)).encode() for i in range(100)]
        self.assertEqual(seasonal([series],[25,29,41]),[[[0.]],[[4.]],[[16.]]])
        for d in (3,21,42):
            leads,groups=axes(d)
            self.assertEqual(np.bincount(leads).tolist(),[d//3]*3)
            if groups:self.assertTrue(np.all(sum(groups.values())==1))


if __name__=='__main__':unittest.main()

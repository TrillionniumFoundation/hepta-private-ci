"""Synthetic tests of forward-only release, active faces, feature isolation and regret certificates."""
from collections import Counter
from datetime import datetime,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from bike import (N,S,RECORD,OFFSET,METHODS,Stream,WINDOW,STRIDE,Bank,Readout,basic,clamp,solution,
                  np,row,Q)
from assess import bounds,compare


class BikeTests(unittest.TestCase):
    def test_uniform_face(self):
        w=solution(np.eye(12))
        np.testing.assert_allclose(w,1/12)
        control=solution(np.diag([1.,2.,3.]))
        np.testing.assert_allclose(control,np.array([6.,3.,2.])/11)

    def test_constrained_face(self):
        stats=Counter()
        c=np.array([[2.,3.],[3.,6.]])
        np.testing.assert_array_equal(solution(c,stats),[1.,0.])
        self.assertEqual(stats['zeros'],1)
        q=row(np.maximum([1.]+[0.]*11,2.**-80))[0]
        self.assertEqual(q,(Q-11,)+(1,)*11)

    def test_kkt_random(self):
        rng=np.random.default_rng(953)
        for n in range(2,13):
            for _ in range(20):
                a=rng.normal(size=(7,n))+rng.normal(size=(1,n))
                k=a.T@a+np.eye(n)
                w=solution(k)
                self.assertAlmostEqual(w.sum(),1.,places=12)
                self.assertGreaterEqual(w.min(),0.)
                self.assertGreaterEqual((k@w).min(),w@k@w-1e-10)
                np.testing.assert_allclose((k@w)[w>0],w@k@w,atol=1e-10)

    def test_stream(self):
        rows=[]
        for j in range(WINDOW+STRIDE):
            t=datetime(2002,1,1)+timedelta(hours=j+3*(j>=46))
            x=[str(j+1),str(t.date()),'1','0','1',str(t.hour),*['0']*4,*[str(j)]*7]
            rows.append(','.join(x).encode())
        source=Stream(rows)
        self.assertEqual(source.gaps,{3:1})
        with self.assertRaises(ValueError):source.read(1)
        with self.assertRaises(ValueError):source.window(1)
        with TemporaryDirectory() as d:
            file=Path(d)/'frames'
            sample=np.full(RECORD,.5)
            sample[0,0,OFFSET]=2.
            with self.assertRaises(ValueError):source.settle(0,sample,file)
            self.assertFalse(file.exists())
            sample.fill(.5)
            y=source.settle(0,sample,file)
            np.testing.assert_array_equal(y[:,0],[672,677,695])
            with self.assertRaises(ValueError):source.settle(0,sample,file)
            self.assertEqual(source.window(1)[0,0],25)
        rows[2]=rows[1].replace(b'2,',b'3,',1)
        with self.assertRaises(ValueError):Stream(rows)

    def test_day_duplicate(self):
        x=np.repeat(np.arange(672.)[:,None],7,axis=1)
        _,_,b=basic(x)
        np.testing.assert_array_equal(b[:,0,2],[648.,653.,647.])
        np.testing.assert_array_equal(b[:,0,0],[671.]*3)

    def test_readout_history(self):
        b=Readout(4)
        np.testing.assert_array_equal(b.get(),0.)
        b.learn(np.ones(S+(4,)),np.ones(S))
        np.testing.assert_allclose(b.get(),1/16)
        self.assertEqual(b.clipped,21)

    def test_wrong_order_and_freeze(self):
        rng=np.random.default_rng(5)
        bank=Bank()
        p=rng.uniform(.1,.9,size=S+(10,))
        y=rng.uniform(size=S)
        with self.assertRaises(ValueError):bank.learn(0,y,y)
        for t in range(66):
            x,w,v=bank.forecast(t,p)
            with self.assertRaises(ValueError):bank.forecast(t,p)
            if t<64:np.testing.assert_array_equal(v[...,1],v[...,5])
            if t==64:np.testing.assert_array_equal(bank.fixed,w)
            if t>64:np.testing.assert_allclose(v[...,1],np.sum(x*bank.fixed,axis=-1))
            bank.learn(t,y,y)
            with self.assertRaises(ValueError):bank.learn(t,y,y)

    def test_regret_bound_and_singular_fallback(self):
        rng=np.random.default_rng(31)
        p=np.full((N,*S,len(METHODS)),.5)
        y=rng.uniform(size=(N,*S))
        z=np.zeros((N,*S,24))
        z[...,12:24]=1/12
        p[...,-1]=clamp(y+.1)
        report=bounds(z,y,p)
        self.assertTrue(report['all_passed'])
        self.assertEqual(len(report['singular_best_single_stream_indices']),21)
        z[0,...,12]=0.
        with self.assertRaises(ValueError):bounds(z,y,p)

    def test_full_rank_regret(self):
        rng=np.random.default_rng(91)
        p=np.zeros((N,*S,len(METHODS)))
        y=rng.uniform(.1,.9,size=(N,*S))
        z=np.zeros((N,*S,24))
        bank=Bank()
        for j in range(N):
            a=clamp(y[j,...,None]+rng.normal(0.,.12,size=S+(10,)))
            x,w,other=bank.forecast(j,a)
            p[j,...,:12]=x
            p[j,...,17]=other[...,5]
            p[j,...,25]=clamp(other[...,5]-.001)
            z[j,...,12:24]=w
            bank.learn(j,y[j],other[...,5])
        r=bounds(z,y,p)
        self.assertTrue(r['all_passed'])
        self.assertFalse(r['singular_best_single_stream_indices'])
        z[3,...,12:24]=np.eye(12)[0]
        with self.assertRaisesRegex(ValueError,'optimality'):bounds(z,y,p)

    def test_groups(self):
        control=np.full(S,.2)
        test=np.full(S,.1)
        self.assertTrue(compare(control,test)['passed'])
        test[:,4:]=.21
        self.assertFalse(compare(control,test)['passed'])


if __name__=='__main__':
    unittest.main()

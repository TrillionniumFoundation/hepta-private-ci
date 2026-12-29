"""Synthetic PM tests. No source values, labels or archived forecasts are read."""
import unittest
from datetime import datetime,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
import pm_score as review
from pm import (Reader,WINDOW,STRIDE,RECORD,OFFSET,METHODS,Corrections,Credit,clamp,transform,
                hints,Q,row,row_block,centered,SCALE)


def fixture():
    rows=[]
    for i in range(WINDOW+2*STRIDE):
        t=datetime(2009,10,1)+timedelta(hours=i)
        pm='NA' if i<3 or i in (5,672,673,695) else str(i)
        rows.append(','.join([str(i+1),*[str(v) for v in (t.year,t.month,t.day,t.hour)],pm,'1','2','3',
                              'NE','4','5','6']).encode())
    return rows


class PMTest(unittest.TestCase):
    def test_causal_fill(self):
        reader=Reader(fixture())
        seen=reader.visible(0)
        self.assertEqual(seen[:7,0].tolist(),[0,0,0,3,4,4,6])
        self.assertEqual(reader.default[0],3)
        self.assertEqual(reader.missing[0],4)
        self.assertEqual(reader.longest[0],3)
        with self.assertRaises(ValueError):reader.read(1)
        with TemporaryDirectory() as d:
            p=Path(d)/'out'
            a=np.full(RECORD,.5)
            a[:,OFFSET]=2.
            with self.assertRaises(ValueError):reader.settle(0,a,p)
            self.assertFalse(p.exists())
            a.fill(.5)
            y,ok=reader.settle(0,a,p)
            self.assertEqual(ok.tolist(),[False,True,False])
            self.assertEqual(y.tolist(),[0.,677.,0.])
            self.assertEqual(reader.visible(1)[-25,0],671)
            with self.assertRaises(ValueError):reader.settle(0,a,p)

    def test_invalid_and_clock(self):
        rows=fixture()
        rows[1]=rows[0].replace(b'1,',b'2,',1)
        with self.assertRaisesRegex(ValueError,'hour'):Reader(rows)
        rows=fixture()
        rows[1]=rows[1].replace(b'NA',b'-inf')
        with self.assertRaisesRegex(ValueError,'finite'):Reader(rows)

    def test_missing_label_isolation(self):
        b=Credit()
        c=Corrections()
        p=np.full((3,10),.4)
        truth=np.array([.25,.5,.75])
        ok=np.array([False,True,False])
        b.forecast(0,p)
        with self.assertRaises(ValueError):b.forecast(0,p)
        c.start(0,np.ones((3,4)),np.ones((25,4)),truth)
        with self.assertRaises(ValueError):c.close(0,truth,ok)
        c.predictions(np.ones((3,8)),np.zeros((3,8)))
        b.learn(0,truth,truth+.1,ok)
        c.close(0,truth,ok)
        self.assertEqual(b.valid.tolist(),[0,1,0])
        self.assertEqual(b.previous[0],0.)
        self.assertEqual(b.previous[2],0.)
        np.testing.assert_array_equal(b.k[0],np.eye(12))
        np.testing.assert_array_equal(c.A[2],4*np.eye(16))
        self.assertGreater(float(c.A[1].sum()),64.)
        for branch in c.branches:
            np.testing.assert_array_equal(branch.cross[0],0.)
            np.testing.assert_array_equal(branch.d[2],0.)
            self.assertEqual(branch.top[2],1/256)
        self.assertGreater(c.hour.max(),0.)

    def test_projected_affine(self):
        rng=np.random.default_rng(41)
        u=np.zeros((1024,12))
        d=np.zeros((1024,8))
        u[:12]=4*np.eye(12)
        d[12:20]=np.eye(8)
        c=Corrections()
        q=np.array([row(rng.uniform(size=12))[0] for _ in range(3)])
        for t in range(29):
            x=rng.uniform(.1,.9,(3,12))
            b=(q/Q*x).sum(axis=-1)
            f=rng.normal(size=(2,3,8))
            m,cheap,est,beta=c.start(t,rng.normal(size=(3,4)),rng.normal(size=(25,4)),b)
            rows=row_block(q,u,d,m,est,beta)
            _,_,_,nominal=c.predictions(f[0],f[1])
            for i in (0,1):
                h=(2*x-1)@u.T+4*f[i]@d.T
                actual=(h*rows[i+1,:,:-1]).sum(axis=1)+rows[i+1,:,-1]
                np.testing.assert_allclose(actual,nominal[:,i+1],atol=2.e-7)
            c.close(t,rng.uniform(size=3),rng.uniform(size=3)>.25)

    def test_full_credit_and_schur(self):
        n=98
        rng=np.random.default_rng(691)
        v=np.zeros((n,*RECORD))
        p=v[...,OFFSET:]
        y=rng.uniform(.05,.95,(n,3))
        mask=rng.uniform(size=(n,3))>.17
        mask[0]=False
        mask[-1]=True
        hourly=rng.uniform(-1,1,(n,25,4))
        c=Corrections()
        book=Credit()
        from hashlib import sha256
        masses=sha256()
        native=sha256()
        for j in range(n):
            a=rng.normal(size=(3,10))
            x,w,post=book.forecast(j,clamp(transform(a,0,1)))
            q=np.array([row(np.maximum(k,2.**-80))[0] for k in w],dtype='<u8')
            from fractions import Fraction
            h=np.array([round(Fraction(sum(int(s)*r for s,r in zip(m,centered(t),strict=True)),Q))
                        for m,t in zip(q,x,strict=True)],dtype='<i8')
            b=.5+h.astype(float)/SCALE
            masses.update(q.tobytes())
            native.update(h.tobytes())
            r=hints(x,b,book.previous)
            m,cheap,est,beta=c.start(j,r,hourly[j],b)
            f=rng.normal(size=(2,3,8))
            proxy,alpha,delta,nominal=c.predictions(f[0],f[1])
            v[j,:,:OFFSET]=np.column_stack([np.zeros(3),np.ones(3),a,w,m,f[0],f[1],proxy,
                                             alpha,delta,cheap[:,2]])
            p[j,:,:24]=clamp(np.column_stack([x,post,b,cheap,nominal[:,[0,2]]]))
            p[j,:,24:]=clamp(nominal[:,2:3])
            c.close(j,y[j],mask[j])
            book.learn(j,y[j],b,mask[j])
        original=review.N
        try:
            review.N=n
            info=dict(digest=dict(masses=masses.hexdigest(),native=native.hexdigest()))
            report=review.controls(v,p,mask,y,info)
            self.assertTrue(all(x['passed'] for x in report['bounds']))
            self.assertLess(max(review.ridge_checks(v,p,mask,y,hourly).values()),1e-10)
            from pm_check import scalar
            inverse=2*y-1
            raw=inverse/(1-abs(inverse))
            cells=np.stack([((p[mask[:,i],i]-y[mask[:,i],i,None])**2).mean(axis=0) for i in range(3)])
            self.assertTrue(scalar(v,raw,mask,cells)['passed'])
            v[5,1,69]+=.1
            with self.assertRaisesRegex(ValueError,'joint regression'):
                review.ridge_checks(v,p,mask,y,hourly)
        finally:
            review.N=original

    def test_all_leads(self):
        baseline=np.ones(3)
        self.assertTrue(review.compare(baseline,np.array([.7,.4,.5]))['passed'])
        self.assertFalse(review.compare(baseline,np.array([.7,.4,1.]))['passed'])


if __name__=='__main__':
    unittest.main()

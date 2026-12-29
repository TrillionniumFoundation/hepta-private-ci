"""Deterministic synthetic checks. Does not use the observed energy table."""
from datetime import datetime,timedelta
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import energy as m
import evaluate_matched as audit
import check_matched as cpp
from controller import Control,outputs
from energy import np


def modes(n,ids):
    k=np.array(list(ids))[:,None]
    p=2*np.arange(n)[None,:]+1
    a=np.cos(np.pi/(2*n)*k*p)*np.sqrt(2/n)
    a[(k*p)%(2*n)==n]=0.
    return a


def sample(n=80):
    rng=np.random.default_rng(6400)
    z=np.empty((n,*m.RECORD))
    X=rng.normal(size=(m.WINDOW+n*m.STRIDE,7))
    book=m.Credit()
    ctrl=Control(modes)
    B=modes(1024,range(1,37)).T
    masses,signed,encoded=sha256(),sha256(),sha256()
    truth=np.empty((n,3))
    actual=np.empty_like(truth)
    for j in range(n):
        end=m.WINDOW+j*m.STRIDE
        h=X[end-m.WINDOW:end]
        mean=h.mean(axis=0)
        dev=np.sqrt(h.var(axis=0)+1e-8)
        center=np.full(3,mean[0])
        scale=np.full(3,dev[0])
        if j<3:
            mu,s,raw,frames=m.candidates(h)
            np.testing.assert_array_equal(center,mu)
            np.testing.assert_array_equal(scale,s)
        else:
            raw=rng.normal(size=(3,10))
            frames=(2*m.transform(h[-25:],mean,dev)-1)[:,[0,1,2,5]]
        g=m.clamp(m.transform(raw,center[:,None],scale[:,None]))
        x,w,post=book.forecast(j,g)
        d=1./np.diagonal(book.k,axis1=1,axis2=2)
        diagonal=(d*x).sum(axis=1)/d.sum(axis=1)
        q=np.asarray([m.row(np.maximum(v,2.**-80))[0] for v in w],'<u8')
        integers=[]
        for a,b in zip(x,q,strict=True):
            total=sum(i*int(k) for i,k in zip(m.centered(a),b,strict=True))
            u,v=divmod(total,m.Q)
            integers.append(u+int(v*2>m.Q or (v*2==m.Q and u%2)))
        h=np.array(integers,'<i8')
        b=.5+h.astype(float)/m.SCALE
        masses.update(q.tobytes())
        signed.update(h.tobytes())
        W=ctrl.start(j,m.hints(x,b,book.previous),frames,b,q,B).astype('<f4')
        batch=np.zeros((3,25,16),'<f4')
        batch[:,:,:4]=frames
        batch[:,-1,4:]=2*x-1
        batch=np.concatenate([batch,np.sqrt(1-batch*batch)],axis=2)
        encoded.update(batch.tobytes())
        raw_h=rng.uniform(-.1,.1,(3,3,1024)).astype('<f4')
        H,nominal,cheap,common,f,delta,alpha=ctrl.adapt(batch,raw_h,x,B)
        out=outputs(H,W)
        np.testing.assert_allclose(nominal,out[:,:4],atol=1e-6,rtol=0)
        mix=ctrl.mix(post[:,-1],cheap,out)
        p=m.clamp(np.column_stack([x,post,diagonal,b,cheap,nominal,out,mix]))
        z[j]=np.column_stack([center,scale,raw,w,common,f.transpose(1,0,2).reshape(3,32),
                              alpha,delta,cheap[:,2],p])
        actual[j]=X[end+np.array(m.LEADS)-1,0]
        truth[j]=m.transform(actual[j],center,scale)
        mask=np.full(3,not m.anchor(j))
        book.learn(j,truth[j],b,mask)
        ctrl.close(j,truth[j],mask)
    meta=dict(supervised=book.valid.tolist(),digest=dict(inputs=encoded.hexdigest(),
              masses=masses.hexdigest(),native=signed.hexdigest()))
    return meta,X,z,actual,truth,z[:,:,m.OFFSET:]


class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trial=sample()

    def test_candidates(self):
        _,values,z,*_=self.trial
        self.assertTrue(cpp.primitives(values,z[:3])['passed'])
        v=np.full((m.WINDOW,7),3.)
        mu,sd,raw,frames=m.candidates(v)
        np.testing.assert_allclose(raw,3.)
        np.testing.assert_array_equal(frames,0.)
        self.assertTrue((sd>0).all())

    def test_issuance(self):
        start=datetime(2021,1,1)
        rows=[f'{start+timedelta(minutes=j*10)},1,2,3,4,5,6,7'.encode() for j in range(m.WINDOW+25)]
        fields=['date',*m.FIELDS]
        reader=m.Reader(fields,rows)
        with self.assertRaises(ValueError):reader.read(1)
        with TemporaryDirectory() as tmp:
            dst=Path(tmp)/'records'
            event=np.full(m.RECORD,.5)
            event[0,m.OFFSET]=1.
            with self.assertRaises(ValueError):reader.settle(0,event,dst)
            self.assertFalse(dst.exists())
            event.fill(.5)
            np.testing.assert_array_equal(reader.settle(0,event,dst),np.ones(3))
            with self.assertRaises(ValueError):reader.settle(0,event,dst)
        rows[17]=rows[16]
        with self.assertRaises(ValueError):m.Reader(fields,rows)

    def test_signals(self):
        info,values,z,_,y,p=self.trial
        old=audit.N
        try:
            audit.N=len(z)
            self.assertLess(audit.signals(info,values,z,y,p),1e-10)
            self.assertLess(max(audit.decisions(z,y,p).values()),1e-10)
            altered=y.copy()
            altered[31::32]=1-altered[31::32]
            self.assertLess(max(audit.decisions(z,altered,p).values()),1e-10)
            bad=z.copy()
            bad[55,1,76]+=.05
            with self.assertRaises(ValueError):audit.decisions(bad,y,p)
        finally:
            audit.N=old

    def test_scalar(self):
        _,_,z,actual,y,p=self.trial
        losses=((p-y[:,:,None])**2).mean(axis=0)
        self.assertTrue(cpp.scalar(z,actual,losses)['passed'])
        bad=z.copy()
        bad[35,2,72]+=.02
        with self.assertRaises(ValueError):cpp.scalar(bad,actual,losses)

    def test_leads(self):
        a=np.full((8,3),.1)
        b=a.copy()
        self.assertFalse(audit.compare(a,b)['passed'])
        b[:,1:]+=.02
        self.assertFalse(audit.compare(a,b)['passed'])
        b[:,0]+=.01
        self.assertTrue(audit.compare(a,b)['passed'])
        self.assertEqual(sum(m.anchor(j) for j in range(m.N)),19)
        self.assertEqual(sum(m.N-1-j for j in range(m.N) if m.anchor(j)),5852)

    def test_mask(self):
        cost=np.ones((m.N,3))
        seen=audit.history(cost)
        np.testing.assert_array_equal(seen[31],seen[32])
        np.testing.assert_array_equal(seen[63],seen[64])
        np.testing.assert_array_equal(seen[-1],608)
        self.assertEqual(len(m.METHODS),len(set(m.METHODS)))


if __name__=='__main__':unittest.main()

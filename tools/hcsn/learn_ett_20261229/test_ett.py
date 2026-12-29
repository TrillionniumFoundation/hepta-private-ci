"""Numerical-domain, issuance, non-interference and regret tests on synthetic series."""
from datetime import datetime,timedelta
from hashlib import sha256
import math
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
from issue import (Bank, HEADER, METHODS, N, OUT, RECORD, RANGE, Reader, S, STRIDE, WINDOW,
                   base, clamp, inverse, np, prob, transform)
from evaluate import compare, regret, link


class ETTTests(unittest.TestCase):
    def test_equal_signal(self):
        x=np.full((2,WINDOW,7),3.5)
        mu,scale,before=base(x)
        np.testing.assert_allclose(mu,3.5)
        np.testing.assert_allclose(scale,1.e-4)
        np.testing.assert_allclose(before,3.5,atol=1e-12)
        y=transform(before,mu[...,None],scale[...,None])
        np.testing.assert_allclose(y,.5,atol=1e-9)

    def test_history_and_seasons(self):
        v=np.arange(WINDOW,dtype=float)
        x=np.broadcast_to(v[None,:,None],(2,WINDOW,7))
        _,_,r=base(x)
        for i,h in enumerate((1,6,24)):
            for method,value in enumerate([671.,659.5,671+h-24,671+h-168,671+h-420,671+h-420+324.]):
                np.testing.assert_allclose(r[:,i,:,method],value)

    def test_station_independence(self):
        x=np.random.default_rng(3).normal(size=(2,672,7))
        y=x.copy()
        y[1]*=19.
        for a,b in zip(base(x),base(y)):
            self.assertTrue(np.array_equal(a[0],b[0]))

    def test_transform(self):
        x=np.arange(-100,101,dtype=float)
        mu=3.4
        sd=2.5
        q=transform(x,mu,sd)
        self.assertTrue((np.diff(q)>0).all())
        np.testing.assert_allclose(inverse(q,mu,sd),x,atol=1e-10)
        np.testing.assert_allclose(inverse(clamp(q),mu,sd),np.clip(x,mu-7*sd,mu+7*sd),atol=1e-10)

    def test_bank_pending_and_frozen(self):
        rng=np.random.default_rng(5)
        b=Bank()
        z=rng.uniform(*RANGE,size=S+(10,))
        target=rng.uniform(size=S)
        with self.assertRaises(ValueError):b.learn(0,target)
        old=None
        for i in range(68):
            _,w,post=b.predict(i,z)
            with self.assertRaises(ValueError):b.predict(i+1,z)
            if i==64:old=w.copy()
            if i>=64:self.assertTrue(np.array_equal(old,b.fixed))
            else:self.assertTrue(np.array_equal(post[...,1],post[...,4]))
            b.learn(i,target)
            with self.assertRaises(ValueError):b.learn(i,target)

    def test_archive_and_failure(self):
        stamp=datetime(2008,1,1)
        rows=[(str(stamp+timedelta(hours=i))+',1,2,3,4,5,6,7').encode()
              for i in range(WINDOW+STRIDE)]
        data=Reader([rows,rows])
        with self.assertRaises(ValueError):data._read(1)
        with self.assertRaises(ValueError):data.prefix(1)
        payload=np.full(RECORD,.5)
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'private'
            malformed=payload.copy()
            malformed[0,0,0,3]=np.nan
            with self.assertRaises(ValueError):data.record(0,malformed,path)
            self.assertFalse(path.exists())
            self.assertEqual(data.sealed,0)
            y=data.record(0,payload,path)
            np.testing.assert_array_equal(y[0,0],np.arange(1,8))
            self.assertEqual(path.stat().st_size,HEADER.size+payload.nbytes+32)
            with self.assertRaises(ValueError):data.record(0,payload,path)
            data.prefix(1)
            with self.assertRaises(ValueError):data.record(1,payload,Path(tmp)/'empty')
        rows[15]=rows[14]
        with self.assertRaisesRegex(ValueError,'calendar'):Reader([rows,rows])

    def test_archive_mutations(self):
        row=b'X,1,2,3,4,5,6,7'
        data=[[row]*(WINDOW+STRIDE*N)]*2
        raw=np.full(RECORD,.5,dtype='<f8').tobytes()
        history=sha256()
        prefix=sha256()
        frames=[]
        seals=[]
        position=0
        for i in range(N):
            n=WINDOW+STRIDE*i
            prefix.update((row+b'\n')*(2*(n-position)))
            position=n
            frame=HEADER.pack(i,n,prefix.digest(),history.digest())+raw
            seal=sha256(frame).digest()
            frames.append(frame+seal)
            seals.append(seal.hex())
            history.update(seal)
        prefix.update((row+b'\n')*48)
        stream=b''.join(frames)
        info=dict(record_bytes=len(stream),receipt=dict(seals=seals,prefix=prefix.hexdigest(),
                  stream=sha256(stream).hexdigest(),chain=history.hexdigest()))
        with TemporaryDirectory() as tmp:
            file=Path(tmp)/'private'
            file.write_bytes(stream)
            self.assertEqual(sum(1 for _ in link(data,file,info)),N)
            with file.open('r+b') as f:
                f.seek(len(frames[0])*3)
                f.write(frames[2])
            with self.assertRaisesRegex(ValueError,'frame'):
                list(link(data,file,info))
            file.write_bytes(stream[:-1])
            with self.assertRaisesRegex(ValueError,'length'):
                list(link(data,file,info))
            file.write_bytes(stream)
            data[0][1]=b'replaced'
            with self.assertRaisesRegex(ValueError,'record order'):
                list(link(data,file,info))

    def test_pathwise_regret(self):
        rng=np.random.default_rng(6)
        t=111
        choices=rng.uniform(*RANGE,size=(t,)+S+(12,))
        truth=rng.uniform(size=(t,)+S)
        cumulative=np.zeros(S+(12,))
        full=np.empty((t,)+S+(len(METHODS),))
        full.fill(.5)
        for i in range(t):
            w=prob(-.5*cumulative)
            full[i,...,:12]=choices[i]
            full[i,...,16]=(w*choices[i]).sum(axis=-1)
            full[i,...,-1]=clamp(full[i,...,16]+rng.normal(0,.01,size=S))
            cumulative+=(truth[i,...,None]-choices[i])**2
        r=regret((full-truth[...,None])**2,full)
        self.assertTrue(r['all_passed'])
        self.assertEqual(r['passed'],42)
        self.assertAlmostEqual(r['nominal_bound'],2*math.log(12))

    def test_both_stations_required(self):
        x=np.ones(S)*.1
        y=np.full(S,.4)
        self.assertTrue(compare(y,x)['passed'])
        y[1]=.05
        self.assertFalse(compare(y,x)['passed'])


if __name__=='__main__':
    unittest.main()

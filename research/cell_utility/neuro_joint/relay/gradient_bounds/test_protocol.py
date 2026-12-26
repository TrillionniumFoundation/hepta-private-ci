from unittest import TestCase

import numpy as np

from ..model import initialize,sigmoid
from ..reduction.tree import readout
from .codec import allocation,layout,rank,receive,refined,send,signed_interval
from .protocol import ABSTAIN,Endpoint,decide,run
from .scoring import added,audit,measure


class Bounds(TestCase):
    def setUp(self):
        self.p = initialize(72,2,True,dtype=float)
        self.width = allocation(self.p)
        self.rng = np.random.default_rng(4747)

    def test_encoding(self):
        x = self.rng.uniform(-1.,1.,(512,5))
        x[:3] = [[0.]*5,[1.]*5,[-1.]*5]
        for i in range(5):
            for j in range(i):
                w = np.full(5,5)
                w[[i,j]] += 1
                raw = send(x,1.,w)
                y,h = receive(raw,1.,len(x),w)
                self.assertEqual(len(raw),4*len(x))
                self.assertTrue(np.all(abs(x-y)<=h+1e-12))
                extra = rank(x,y,h)
                z,r = refined(extra,y,h)
                self.assertTrue(np.all(abs(x-z)<=r+1e-12))
                np.testing.assert_array_equal(r,h/256)
                self.assertEqual(rank(y-h,y,h),bytes(5*len(x)))
                self.assertEqual(rank(y+h,y,h),bytes([255])*(5*len(x)))
                limit,offset,_ = layout(w)
                sentinel = int((limit[0]+1)<<offset[0]).to_bytes(4,"little")
                for invalid in (b"",raw[:-1],bytes(4),sentinel):
                    with self.assertRaises(ValueError):
                        receive(invalid,1.,1,w)

    def test_enclosure(self):
        for factor in (0.,.001,1.,10.,100.):
            x = self.rng.normal(size=(4096,5))
            h = self.rng.random(x.shape)*factor
            lo,hi = signed_interval(x,h,self.p)
            for _ in range(12):
                point = x+self.rng.uniform(-1.,1.,x.shape)*h
                ref = sigmoid(readout(point,self.p)[0])
                self.assertTrue(np.all((lo<=ref)&(ref<=hi)))

    def test_synthetic(self):
        v = self.rng.uniform(-1.,1.,(8,825,5))
        v[:,:64] = 0.
        ref = sigmoid(readout(added(v),self.p)[0])
        report = audit(v,np.ones(8),self.p,ref)
        self.assertLessEqual(report["signed"]["initial"],report["ordinary"]["initial"])
        for tight in (False,True):
            for rate in (32,35,40,361):
                result = measure(v,np.ones(8),self.p,ref,None,rate,tight)
                self.assertEqual(result["disagreements"],0)
                self.assertEqual(result["violations"],0)
                self.assertLessEqual(result["debit"],rate*len(ref))
        ties = np.zeros((8,512,5))
        for rate,count in ((32,4),(35,9),(40,17)):
            status,log = run(ties,np.ones(8),self.p,rate*512)
            self.assertEqual(log["floor"],count)
            self.assertEqual((status==0).sum(),count)
            self.assertTrue(np.isin(status,[0,ABSTAIN]).all())

    def test_missing(self):
        x = np.zeros((512,5))
        remote = Endpoint(x,1.,self.width)
        remote.exchange(None)
        with self.assertRaises(ValueError):
            remote.exchange(b"\xff"*64)
        with self.assertRaises(ValueError):
            decide(x,np.ones(8),self.p,35*512,True,lambda request:[bytes(2048)]*6)
        with self.assertRaises(ValueError):
            decide(x,np.ones(8),self.p,35*512,True,lambda request:[bytes(2047)]*7)
        status,ledger = decide(x,np.ones(8),self.p,28*512,True,lambda request:self.fail())
        self.assertIsNone(status)
        self.assertEqual(ledger["debit"],0)

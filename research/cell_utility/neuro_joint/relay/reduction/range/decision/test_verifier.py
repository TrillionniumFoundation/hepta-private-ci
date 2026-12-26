from unittest import TestCase

import numpy as np

from ....model import initialize,sigmoid
from ...tree import readout
from .verifier import coarse,dispatch,interval,receive,request_mask,retry,send


class Checker(TestCase):
    def test_threshold(self):
        x = np.array([.5,.5,.499,.501])
        h = np.array([.5,.501,.51,.6])
        np.testing.assert_array_equal(request_mask(x,h),[False,True,True,False])
        p = initialize(73,2,True,dtype=np.float64)
        zeros = np.zeros((8,17,5))
        root,r,_ = dispatch(zeros,[1.]*8)
        low,high = interval(root,r,p)
        mask = request_mask(low,high)
        self.assertTrue(mask.all())
        q,ask,reply = retry(zeros,root,mask,p)
        self.assertEqual((ask,reply),(119,4760))
        self.assertTrue((q==.5).all())

    def test_framing(self):
        source = np.ones((3,5))
        mask = np.array([True,False,True])
        with self.assertRaises(ValueError):
            send(source,mask,b'\x01')
        frame = send(source,mask,b'\x01\x01')
        self.assertEqual(len(frame),80)
        for bad in (frame[:-1],frame+b'a',np.float64(np.nan).tobytes()+frame[8:]):
            with self.assertRaises(ValueError):
                receive(bad,2)

    def test_enclosure(self):
        p = initialize(76,2,True,dtype=np.float64)
        rng = np.random.default_rng(17)
        values = rng.uniform(-1,1,(8,1024,5))
        root,r,size = dispatch(values,[1.]*8)
        self.assertEqual(size,35*1024)
        ref = sigmoid(readout(values.sum(axis=0),p)[0])
        for fn in (interval,coarse):
            low,high = fn(root,r,p)
            self.assertTrue(((low<=ref)&(ref<=high)).all())
            q,_,_ = retry(values,root,request_mask(low,high),p)
            np.testing.assert_array_equal(q>.5,ref>.5)

    def test_complete_trial(self):
        from ....corpus import Corpus
        from .scoring import trial
        p = initialize(88,2,True)
        data = Corpus(np.zeros((32,320),np.float32),np.arange(32)%2,np.arange(32),
                      np.arange(32)%2,np.array([]),{})
        scores,_ = trial(data,p)
        self.assertEqual(scores["interval"]["ties"],32)
        self.assertEqual(scores["interval"]["payload"],322*32)

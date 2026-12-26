from unittest import TestCase
from . import device as d
from ..student_teacher_likelihood.test_device import synthetic


class Pipeline(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session=d.compiled()
        cls.model=synthetic(cls.session.__enter__()[0])

    @classmethod
    def tearDownClass(cls):
        cls.session.__exit__(None,None,None)

    def test_period(self):
        np=d.np
        signals=np.full((128,1),3,dtype=np.uint8)
        signals[:2]=2
        indices=np.zeros_like(signals,dtype=np.uint16)
        for lag in range(7):
            cfg=d.config([d.d.a.Gate(d.d.a.ONCE,1)],4,lag)
            ready=np.ones_like(signals)
            needs,actions=d.apply(self.model,cfg,indices,signals,ready)
            expected=[1,3]+[5]*lag+[2]*(62-lag)+[1]+[0]*63
            self.assertEqual(needs[:,0].tolist(),expected)
            self.assertEqual(d.reference(self.model,cfg,(3-signals[:,0]).tolist()).tolist(),expected)
            self.assertEqual(actions[:,0].tolist(),[2 if x==2 else 0 for x in expected])
            ready[2]=0
            needs,actions=d.apply(self.model,cfg,indices,signals,ready)
            self.assertEqual(needs[3:64,0].tolist(),[0]*61)
            self.assertEqual(int(actions.sum()),0)

    def test_cutoff(self):
        for g in range(1,7):
            with self.assertRaises(ArithmeticError):
                d.config([d.d.a.Gate(d.d.a.WINDOW,0,-1,1)]*(15-g),4,g)

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from . import core as c
from ..student_teacher_onlinefit.test_native import synthetic


class Check(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=TemporaryDirectory()
        cls.lib,_=c.build(Path(cls.temp.name))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_collision(self):
        self.assertEqual(sum(c.collision(self.lib).values()),2)

    def test_equal(self):
        changes,states=synthetic()
        reference=np.array([np.rint(c.s.Q*np.linalg.solve(*c.s.unpack(table))) for table in states])
        for mode in c.KINDS:
            rows,usage,clocks=c.play(self.lib,mode,1,changes,np.zeros(len(changes),dtype=np.uint8))
            self.assertTrue(np.array_equal(rows["q"][:,5],reference))
            self.assertGreater(sum(clocks),0)

    def test_scale(self):
        x=np.zeros((4,85),dtype=np.int64)
        x[:,1]=[0,1,1,1]
        x[:,4]=2*x[:,1]
        x[:,8]=[1,0,1,1]
        x[:,12]=3*x[:,8]
        y=np.array([1,0,1,1])
        gram=x.T@x
        rng=np.r_[gram[c.s.TRI],x.T@y].astype("<i2")
        data=np.asarray([rng,rng,-rng,rng],dtype="<i2")
        labels=np.array([0,1,0,0],dtype=np.uint8)
        exact=np.rint(c.s.Q*np.linalg.solve(gram+4*np.eye(85),x.T@y))
        for tag in c.KINDS:
            records,prices,_=c.play(self.lib,tag,2,data,labels)
            self.assertTrue(np.array_equal(records["q"][0,5],exact))
            self.assertTrue(np.array_equal(records["q"][3,5],exact))
            self.assertFalse(records["q"][2,5].any())
            if tag=="proportional":
                self.assertEqual((prices["active"][0],prices["reduced"][0]),(4,2))

    def test_half(self):
        data=np.zeros((1,c.s.w.SIZE),dtype="<i2")
        data[0,0]=2757
        data[0,1]=1
        data[0,c.s.w.N]=12149
        data[0,-c.s.w.N]=1
        rows,_,_=c.play(self.lib,"active",1,data,np.zeros(1,dtype=np.uint8))
        self.assertEqual(rows["fallback"][0],3)
        self.assertEqual(tuple(rows["q"][0,5,:2]),(6076,0))

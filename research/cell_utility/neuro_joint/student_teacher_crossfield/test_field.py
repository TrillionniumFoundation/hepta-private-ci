import unittest

import numpy as np

from . import field as f,device,split


class Fields(unittest.TestCase):
    def test_unchanged(self):
        self.assertEqual(f.semantics("release every drill"),f.semantics("cancel all drill"))
        self.assertEqual(f.semantics("finish duo loans except item1"),(2,1,0,1))
        self.assertEqual(f.semantics("review one sky or pine"),(0,0,1,0))

    def test_separation(self):
        samples=np.zeros((4,1,4,8),np.int64)
        for i in range(4):
            samples[i,0,0,i]=5
        panel=f.ceiling(samples)
        winners=split.partition([v[0] for v in panel])
        self.assertEqual([v[0] for v in winners],[5,10,15,20])
        self.assertIsNotNone(f.witness([b"key"],samples,0))
        self.assertIsNone(f.witness([b"key"],samples,2))

    def test_key(self):
        cubes=np.zeros((9,4,9),np.int64)
        cubes[:,:,0]=2
        cubes[0,:,2]=1
        cubes[1,:,2]=-1
        self.assertEqual(device.restrict({765:cubes},1,9,7,2)["gross"],4)
        self.assertEqual(device.restrict({765:cubes},0,9,8,0)["gross"],0)

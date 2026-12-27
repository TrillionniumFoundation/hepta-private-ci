import unittest
import numpy as np

from .assemble import aggregate,keys,maps


class Fields(unittest.TestCase):
    def test_whole_batch(self):
        seq=bytes([0,2,2,33,32,1,3,1,32])
        single=keys(330,seq)
        self.assertEqual(single[-1],(1,bytes([1,3,1,32])))
        self.assertEqual(single[7],(330,0,seq))
        other=keys(331,bytes([0,2,2,32,33,1,3,1,32]))
        self.assertEqual(single[-1],other[-1])
        self.assertNotEqual(single[6],other[6])
        values,checked=maps([single,other])
        self.assertEqual(values["R"].tolist(),[0,1])
        self.assertEqual(len(checked),11)

    def test_skip_unseen(self):
        ids=np.array([0,1,2,0])
        v=np.array([[4,0,-1,-1]])
        y=np.array([[0,0,1,1],[0]*4,[1,0,0,0],[0]*4])
        a,b=aggregate(ids,v,y)
        self.assertEqual(a.tolist(),[[3,-1]])
        self.assertEqual(b.sum(axis=0).tolist(),[2,1])

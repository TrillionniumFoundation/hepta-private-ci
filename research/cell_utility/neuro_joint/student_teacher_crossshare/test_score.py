import unittest
import numpy as np
from .score import score_task, unpack, reduce, COUNT, SIZE


class Pairing(unittest.TestCase):
    def test_weighting(self):
        choices=np.ones((5,2,SIZE),dtype=np.uint8)
        yes=score_task(np.array([1,2,1,3,1]),choices)
        row=reduce([(5,yes[0]),(1,np.full(SIZE,-1))])
        self.assertEqual(row["scale"],10)
        self.assertTrue(np.all(row["raw"]==4))
        self.assertTrue(np.all(row["macro"]==0))
        self.assertTrue(np.all(row["loss"]==1))

    def test_unused_padding(self):
        self.assertEqual(unpack(bytes(976),1).shape,(1,2,3900))
        with self.assertRaises(ValueError):
            unpack(bytes(975)+bytes([128]),1)

    def test_count(self):
        self.assertEqual([(COUNT==k).sum() for k in range(1,4)],[36,828,3036])

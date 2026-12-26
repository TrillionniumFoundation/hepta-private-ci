import itertools
import unittest
import numpy as np

from projection_limit import ceiling, maximum, partition
from sequence import summarize


class SequenceTest(unittest.TestCase):
    def test_mutually_exclusive(self):
        ids = [0,0,1,1,1,1]
        y = np.array([0,1,1,1,2,2])
        blocks = [slice(i,i+2) for i in range(0,len(y),2)]
        c = ceiling(ids,y,blocks)
        self.assertEqual(c["minimum_misses"],3)
        self.assertEqual(c["internally_inconsistent"],1)
        self.assertEqual(c["maximum_full"],1)
        self.assertEqual(ceiling(ids,y,blocks,[0,0,1,1,2,2])["maximum_full"],2)

    def test_small_exhaustion(self):
        rng = np.random.default_rng(26)
        spans = [slice(i,i+3) for i in range(0,24,3)]
        for _ in range(10):
            keys = rng.integers(4,size=24)
            target = rng.integers(3,size=24)
            c = ceiling(keys,target,spans)
            errors,full = [],[]
            for f in itertools.product(range(3),repeat=4):
                hit = target==np.asarray(f)[keys]
                errors.append(np.sum(~hit))
                full.append(sum(bool(hit[sl].all()) for sl in spans))
            self.assertEqual(c["minimum_misses"],min(errors))
            self.assertEqual(c["maximum_full"],max(full))

    def test_prefix(self):
        hits = summarize(np.array([0,1,1,2,0]),np.array([0,0,1,2,0]),
                         [slice(0,3),slice(3,5)])
        self.assertEqual(hits["hits"],4)
        self.assertEqual(hits["matched_before_exit"],3)
        self.assertEqual(hits["full"],1)
        self.assertEqual(hits["first_three"],0)

    def test_width(self):
        x = np.zeros((3,65),dtype=np.uint8)
        x[2,-1] = 1
        self.assertEqual(partition(x).tolist(),[0,0,1])
        self.assertEqual(maximum(0,[]),0)


if __name__=="__main__":
    unittest.main()

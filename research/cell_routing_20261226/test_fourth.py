from itertools import product
import unittest

import numpy as np

from fourth_frame import BITS, accumulate, encode_counts, decode
from fourth_solve import columns, frozen_readout


def row(x):
    return np.array([*x,*([0]*(BITS-len(x)))],dtype=np.uint8)


class Fourth(unittest.TestCase):
    def test_four_is_necessary(self):
        a,b = [accumulate((row(bits),0) for bits in product(range(2),repeat=4)
                          if sum(bits)%2 == r) for r in range(2)]
        self.assertEqual({k:v for k,v in a.items() if len(k)<=3},
                         {k:v for k,v in b.items() if len(k)<=3})
        self.assertEqual((a[0,1,2,3], b[0,1,2,3]), (1,0))
        wa,wb = [frozen_readout(h,[(0,1),(2,3)],1) for h in (a,b)]
        self.assertGreater(np.max(np.abs(wa[2]-wb[2])),1e-4)

    def test_peer_equivalence(self):
        left = accumulate([(row([1,1]),1),(row([0,0]),0)])
        right = accumulate([(row([1,0]),0),(row([0,1]),1)])
        self.assertEqual(columns(left),[])
        self.assertEqual(columns(right),[])
        self.assertEqual(columns(left+right),[(0,1)])

    def test_small_frame(self):
        counts = accumulate([(row([1,1]),1),(row([0,0]),0)])
        a,report = encode_counts(counts,b"x"*32,2,2)
        self.assertEqual(decode(a,b"x"*32,2,2),counts)
        self.assertEqual(len(a),min(report["dense_z"],report["sparse_z"]))
        with self.assertRaises(ValueError):
            decode(a,b"x"*32,1,2)


if __name__ == "__main__":
    unittest.main()

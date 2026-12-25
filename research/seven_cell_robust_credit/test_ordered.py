"""Tests for the vote bound and independent exact verifier."""
from collections import Counter
from itertools import product
import unittest

import numpy as np
from ordered_check import verify_dual
from rank_boxes import bounds
from stream_verify import classify,proven
from stream_votes import order



class IntegerTests(unittest.TestCase):
    def test_bounds_against_all_small_suffixes(self):
        rng=np.random.default_rng(28170)
        seen=0
        for size in (7,9,15):
            for classes in (2,3,4):
                for _ in range(25):
                    bank=[(rng.integers(0,5,size=4).tolist(),i%classes) for i in range(size)]
                    prefix=rng.integers(0,5,size=2).tolist()
                    possible={classify(bank,prefix+list(u)) for u in product(range(5),repeat=2)}
                    rows=np.array([row for row,y in bank])
                    labels=np.array([y for row,y in bank])
                    mat=np.abs(rows[:,None,2:]-rows[None,:,2:]).sum(2)
                    mat=(mat+np.abs(rows[:,:2]-prefix).sum(1))*size+np.arange(size)
                    for c in range(classes):
                        ans=bounds(mat,labels,c,lambda a,b,i,j:(a,-i)>(b,-j))
                        self.assertEqual(ans,proven(bank,prefix,c))
                        if ans:
                            self.assertEqual(possible,{c})
                            seen+=1
        self.assertGreater(seen,0)

    def test_proof_cannot_silently_drop_a_quartet(self):
        bank=[([i],i%2) for i in range(8)]
        with self.assertRaises((ValueError,KeyError)):
            verify_dual(bank,[],0,{"rules":{}},Counter())

    def test_gap_requires_strict_positive_margin(self):
        bank=[([i],i%2) for i in range(8)]
        tree={"rules":{"1,3,5,7":{"":{"1":1,"0":-1}}}}
        with self.assertRaises(ValueError):
            verify_dual(bank,[],0,tree,Counter())

    def test_no_holes_in_integer_split(self):
        bank=[([i],i%2) for i in range(8)]
        with self.assertRaises(ValueError):
            verify_dual(bank,[],0,{"axis":0,"mid":255,"a":{},"b":{}},Counter())

    def test_order_only_uses_bank(self):
        bank=[([17,1,7,2],0),([13,2,7,6],1),([5,2,7,3],0),([8,1,7,7],1)]
        self.assertEqual(order(bank,1,"variance"),[3,1,2])


if __name__=="__main__":
    unittest.main()

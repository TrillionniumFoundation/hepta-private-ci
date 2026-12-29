"""Offline checks independent of large source tables and historical programs."""
import itertools
import json
import unittest

from pathlib import Path

import numpy as np

if __package__:
    from . import fee_guard, recompute
else:
    import fee_guard
    import recompute


class Reviews(unittest.TestCase):
    def test_exact_pairing(self):
        for x in ([2,2,2,2],[0,0],[-3,1,3,0,2],[-1,3,-2]):
            brute = sum(abs(sum(v*t for v,t in zip(x,s)))>=abs(sum(x))
                        for s in itertools.product((-1,1),repeat=len(x)))/2**len(x)
            self.assertEqual(recompute.exact_sign_flip(x),brute)

    def test_actors(self):
        base = [dict(split='all',model='m',accuracy='0.85',actor=i) for i in range(27)]
        self.assertEqual(sum(recompute.actors(base,1)['m']),459)
        for rows in (base+[base[0]],base[1:],[dict(base[0],accuracy='.83')]+base[1:]):
            with self.assertRaises(ValueError):
                recompute.actors(rows,1)

    def test_worst_case(self):
        # Root can stop for zero. Flipped route reaches the left child with probability 3/4.
        # The child's gamble returns 1/2 before the common charge. Other outcome returns zero.
        at = np.where((fee_guard.GRID==[0,-2,0,2,6,2]).all(axis=1))[0].item()
        action = np.array([[[[2,1,0]]]],np.int64)
        for twice in fee_guard.FEES_X2:
            predicted = fee_guard.actual(twice,action)[at,0,0,0]
            self.assertEqual(predicted,48-22*twice)

    def test_all_controls(self):
        saved = json.loads(Path(__file__).with_name('fee_guard.json').read_text())
        self.assertEqual(fee_guard.run(),saved)
        a = saved['arms']
        self.assertGreater(a['paired_bounds']['states_changed'],a['separate_bounds']['states_changed'])
        self.assertGreater(a['single_fee']['root_by_fee']['2.0']['negative'],0)
        self.assertGreater(a['paired_bounds']['root_by_fee']['3.0']['negative'],0)


if __name__=='__main__':
    unittest.main()

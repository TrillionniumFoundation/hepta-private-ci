import json
from pathlib import Path
import unittest
import numpy as np
from . import residual_rank as rr


class Rank(unittest.TestCase):
    def test_obstruction_and_extra_channel(self):
        o = json.loads(Path(__file__).with_name('residual_rank.json').read_text())
        self.assertEqual(rr.compact(o['groups']),o['summary'])
        for group in o['groups']:
            n = 16 if group['protect'] else 8
            self.assertEqual((group['raw']['rank'],group['hidden']['rank']),(n,n))
            for row in group['requests']:
                self.assertGreater(row['s5'],4.9)
                self.assertLess(row['s6'],1e-10)
                self.assertAlmostEqual(row['tail'],row['scores']['four']['f64_error'],places=9)
                for key in ('head','minimax','five'):
                    val = row['scores'][key]
                    self.assertTrue(val['protected_set'])
                    if group['protect']:
                        self.assertEqual(val['other_indices'],[])
                    if key!='head':
                        self.assertAlmostEqual(row['min_effect'],val['worst'],places=9)
        self.assertEqual([o['summary'][0]['methods'][k]['changed'] for k in ('head','five')],[63,62])

    def test_worst_unit_direction(self):
        rng = np.random.default_rng(42612)
        x = rng.normal(size=(5,24))
        rhs = np.eye(5)[:,1]
        p = np.linalg.pinv(x)
        q = p@rhs
        rnd = rng.normal(size=24)
        v = q+rnd-p@(x@rnd)
        np.testing.assert_allclose(x@v,rhs,atol=1e-12)
        self.assertAlmostEqual(q@v/np.linalg.norm(q),np.linalg.norm(q))
        self.assertGreater(np.linalg.norm(v),np.linalg.norm(q))

    def test_exception_when_aligned(self):
        # The dimension argument needs both directions outside their spans.
        m = np.diag([5.,4.,3.,2.,0.])
        for i,j,r in ((0,4,4),(4,0,4),(4,4,5)):
            v = m.copy()
            v[i,j] += 1.
            self.assertEqual(np.linalg.matrix_rank(v),r)

from unittest import TestCase

import numpy as np

from . import oracle as o


class Oracle(TestCase):
    def test_rank_and_nearest(self):
        table=np.zeros(o.s.w.SIZE,dtype=np.int64)
        table[0]=table[-o.s.w.N]=1
        self.assertEqual(o.rank(table),1)
        self.assertEqual(o.rank(-table),1)
        q,margin,ties=o.solution(table)
        self.assertEqual(q[0],round(o.s.Q/5))
        self.assertFalse(any(q[1:]))
        self.assertFalse(ties)
        self.assertGreater(margin,0)

    def test_tie(self):
        self.assertEqual(o.exact.tie(1)["rounded"][1],0)
        self.assertEqual(o.exact.tie(3)["rounded"][1],-2)

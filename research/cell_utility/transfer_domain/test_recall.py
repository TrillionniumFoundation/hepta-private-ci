import unittest

import numpy as np

from .recall import Banks, statistic


class Memory(unittest.TestCase):
    def test_queues_and_expiration(self):
        b = Banks("majority")
        self.assertIsNone(b.head())
        for label in [0]*17+[1]*17:
            x = np.ones((3,65),int)
            y = np.full(3,label)
            b.commit(y,statistic(x,y,.5))
        self.assertEqual(b.size(),32*65*67*8)
        self.assertEqual(b.last,1)
        self.assertEqual(b.head()[0],[0]*65)
        y = np.zeros(3,int)
        b.commit(y,statistic(x,y,.5))
        self.assertEqual(b.last,0)
        self.assertEqual(b.head()[1],[0]*65)

    def test_stats(self):
        x = np.ones((4,65),int)
        y = np.array([0,1,1,1])
        for a,t in ((0,[1,3]),(.5,[1.5,2.5]),(1,[2,2])):
            s = statistic(x,y,a)
            np.testing.assert_allclose(s[-1,-2:],t)

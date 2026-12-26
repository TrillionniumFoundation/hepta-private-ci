import unittest

from . import core as c


class Sparse(unittest.TestCase):
    def test_hitting(self):
        for mask in (0,1,2,101,1023,4103,23115):
            edges=[i+1 for i in c.indices(mask)]
            best=min(q.bit_count() for q in range(32) if all(q&e for e in edges))
            test=c.cover(edges)
            self.assertEqual(test.bit_count(),best)
            self.assertTrue(all(test&e for e in edges))

    def test_combination(self):
        a=c.np.zeros((2,c.N+1),dtype=c.np.int64)
        a[0,:2]=(1,1)
        a[1,:2]=(-1,1)
        a[0,-1]=1
        self.assertEqual({2},set(c.initial(a)))
        self.assertEqual(c.witness(a,1)[0],2)
        self.assertIsNone(c.witness(a,2))

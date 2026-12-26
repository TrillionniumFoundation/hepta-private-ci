from unittest import TestCase
import zlib
from . import run as r


class TestSolver(TestCase):
    def test_counts(self):
        histogram,edges=r.sizes()
        self.assertEqual(sum(histogram.values()),104651)
        self.assertEqual(edges,32536664)

    def test_zero(self):
        orders=[r.d.ORIGINAL]
        payload=bytes([1,0])+bytes(24*3*7480)+bytes(orders[0])
        outcomes,_,_=r.native(payload,orders)
        choice,stats=outcomes[0]
        self.assertEqual(stats["cold"],72*(30+len(zlib.compress(bytes(7480),1))))
        self.assertEqual(r.profile(choice),r.profile(orders[0]))
        self.assertEqual(stats["new_subsets"],104650)

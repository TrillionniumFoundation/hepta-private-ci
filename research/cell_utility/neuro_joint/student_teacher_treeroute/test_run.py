from unittest import TestCase
from . import run as r


class TestTraffic(TestCase):
    def test_edges(self):
        for order in (r.d.ORIGINAL,r.b.shuffled()):
            all_pairs=r.required(order,0)
            self.assertEqual(len(all_pairs),24)
            for index,owner in enumerate(order,start=1):
                path=r.required(order,owner)
                self.assertTrue(path<=all_pairs)
                self.assertEqual(len(path),r.b.depth(index))

    def test_fee(self):
        zeros=[0]*r.w.SIZE
        self.assertLess(r.fee(zeros),r.w.GRAM.size+30)

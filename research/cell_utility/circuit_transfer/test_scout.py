from fractions import Fraction as Q
import unittest

from scout import mix, prefix_pick


class Scout(unittest.TestCase):
    def test_no_future_pull(self):
        def rows():
            yield 0, Q(1,2), Q(1,2)
            yield 8, Q(3,4), Q(1,2)
            yield 32, Q(1), Q(2,5)
            raise AssertionError("future data used")
        chosen = prefix_pick(rows(),stop=True,protect=True)
        self.assertEqual(chosen,dict(retain=8,observed=32,scans=3))

    def test_first_tie(self):
        path = [(0,0,1),(8,Q(1,2),1),(32,Q(1,2),1),(128,1,0)]
        self.assertEqual(prefix_pick(path,stop=False,protect=True)["retain"],8)
        self.assertEqual(prefix_pick(path,stop=False,protect=False)["retain"],128)
        for broken in ([],path[1:],path[::2],[(0,0,1),(8,2,0)]):
            with self.assertRaises(ValueError):
                prefix_pick(broken,stop=False,protect=True)

    def test_strictly_old(self):
        rows = [(0,0,Q(3,4)),(8,1,Q(1,2)),(32,1,1)]
        self.assertEqual(prefix_pick(rows,stop=True,protect=True)["retain"],0)
        self.assertEqual(prefix_pick(rows,stop=False,protect=True)["retain"],32)

    def test_swapped_routing(self):
        a,b = dict(full=1,old_full=0),dict(full=0,old_full=1)
        for p in (Q(0),Q(1,10),Q(1)):
            self.assertEqual(mix(a,b,p),dict(full=1-p,old_full=1-p))
        with self.assertRaises(ValueError):
            mix(a,b,-1)

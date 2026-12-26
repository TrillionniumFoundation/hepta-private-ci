from collections import Counter
import itertools
import unittest

from .tree import cut, dominates, reschedule


class TreeProof(unittest.TestCase):
    def test_swaps(self):
        outcomes = ((0,()),(4,()),(5,()))
        for left,right in itertools.product((1,2),repeat=2):
            for x,y in itertools.product((.01,.05,.12),repeat=2):
                public = dict(read_delay=[left,right],read_price=[x,y])
                early = (2,((1,outcomes),))
                late = (1,((2,outcomes),))
                for old in (early,late):
                    changed = reschedule(public,old,Counter())
                    expected = old
                    if (left,right)==(2,1) and x!=y:
                        expected = early if x<y else late
                    self.assertEqual(expected,changed)

    def test_require_same_observation_times(self):
        old = {((2,1),):(5,3,.13),((2,2),):(4,3,.1)}
        self.assertTrue(dominates(old,dict(old)))
        for key,item in [(((2,1),),(5,3,.2)),(((2,1),),(4,3,.05)),
                         (((2,1),),(5,2,.02)),(((1,1),),(5,3,.01))]:
            new = dict(old)
            del new[((2,1),)]
            self.assertFalse(dominates(old,new))
            new[key] = item
            self.assertFalse(dominates(old,new))

    def test_cut(self):
        for sequence in itertools.product((0,4,5),repeat=3):
            node = (1,((2,tuple((k,()) for k in sequence)),))
            self.assertEqual(cut(node),(sequence[0],()) if len(set(sequence))==1 else node)
        for invalid in ((1,()),(6,()),(4,((0,()),)),(2,((4,()),(5,())))):
            self.assertRaises(ValueError,cut,invalid)

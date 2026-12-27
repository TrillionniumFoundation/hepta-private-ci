"""Small exact examples for posterior compression and targeted mappings."""
from itertools import permutations
from unittest import TestCase

from . import buy as b


class Checks(TestCase):
    def test_group(self):
        for row in permutations(range(1,7)):
            canonical,p,invert = b.canonicalize(row)
            reindexed = b.reorder(row,b.TRANSFORMS[b.PERMS.index(p)])
            self.assertEqual(canonical,reindexed[::-1] if invert else reindexed)
            for cue in range(4):
                self.assertEqual(b.options(canonical,True)[cue],
                                 b.options(row,True)[p[cue]])

    def test_root(self):
        random = b.options(b.ROOT,False)[0]
        self.assertEqual(tuple(random for _ in range(4)),b.options(b.ROOT,True))
        self.assertEqual(sorted(p for _,p in random),[b.F(1,4),b.F(1,4),b.F(1,2)])
        self.assertEqual(random,b.options((5,)*6,False)[0])

    def test_one_weak_or_conclusive_cue(self):
        for child,_ in b.options(b.ROOT,False)[0]:
            self.assertEqual(b.price(child,b.F(1,2)),b.price(b.ROOT,b.F(1,2)))
        self.assertEqual(b.price(b.KNOWN,b.F(0)),(0,0))

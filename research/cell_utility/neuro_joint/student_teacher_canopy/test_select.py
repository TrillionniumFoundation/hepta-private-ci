from unittest import TestCase

from . import placement as m

p=m.p


class Check(TestCase):
    def test_masks(self):
        for k in p.MASKS:
            self.assertEqual(k,p.decode(p.code(k)))
        for k in (-1,512,65535):
            with self.assertRaises(ArithmeticError):
                p.code(k)
        with self.assertRaises(ArithmeticError):
            p.decode(bytes([0,2]))

    def test_rank(self):
        self.assertEqual(m.rank(({1,2},{2,3},{1,3})),3)
        self.assertEqual(m.rank(({1,2},{1},{2})),2)

    def test_grid(self):
        inventory,chosen,masks=m.select([*p.IDS]*3)
        self.assertEqual(masks[-1],511)
        self.assertEqual(inventory[511]["rank"],18)
        self.assertEqual(inventory[511]["single"],22)
        self.assertEqual(inventory[511]["maximum_depth"],2)
        self.assertEqual(inventory[511]["fanout"],14)
        self.assertEqual(inventory[511]["hops"],138)
        self.assertEqual(inventory[0]["hops"],222)
        for q in m.RANKS:
            self.assertEqual(chosen[2,q],0)
            self.assertEqual(chosen[3,q],0)
        for d in m.LIMITS:
            self.assertEqual(chosen[d,0],0)
            for q in m.RANKS[1:]:
                self.assertLessEqual(inventory[chosen[d,q]]["hops"],inventory[chosen[d,q-1]]["hops"])

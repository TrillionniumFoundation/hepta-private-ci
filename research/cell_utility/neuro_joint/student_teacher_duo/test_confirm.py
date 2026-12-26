from unittest import TestCase

from . import confirm as x


class Streams(TestCase):
    def test_labels(self):
        points=[x.point(5,j) for j in range(x.COUNT)]
        self.assertEqual(len(set(points)),6144)
        self.assertEqual({s>>256 for s,_ in points},set(range(32,38)))
        self.assertEqual({s%(1<<256) for s,_ in points},{5})
        self.assertEqual(max(i for _,i in points),1023)
        self.assertTrue(all(x.g.PANEL[kind]>=1024 for kind in x.KINDS))
        for value in (-1,6144):
            with self.assertRaises(ArithmeticError):
                x.point(5,value)

    def test_gate_budget(self):
        bill=x.tree.ledger(x.COUNT,4,1)
        self.assertEqual(bill["sends"],145)
        self.assertEqual(bill["wire"],145*6144)
        self.assertEqual(bill["frames"],94*6144)

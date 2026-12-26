from itertools import permutations,product
from unittest import TestCase
from .wire import WIDTH,Ledger,encode,decode
from .funding import table,boundary,exercise,RICH
from .run import replay


class Cash(TestCase):
    def test_independent(self):
        # Four positions and six distinct opportunities.
        rows = [[(1,6,2,24),(2,3,2,15)],[(1,3,2,12)],[(1,6,2,27)],
                [(1,6,2,30),(2,3,2,6)]]
        bank = ["double","continue"]
        layout = (0,1,0,1)
        scheduled = [bank[i] for i in layout]
        for mode in WIDTH:
            model = table(rows,True,bank,mode)
            bound = boundary(model,rows,True,bank,layout,mode,True)
            worst = 0
            for order in permutations(range(4)):
                for path in product(*(range(1<<len(rows[j])) for j in order)):
                    result = exercise(rows,order,path,True,scheduled,mode,RICH)
                    worst = max(worst,RICH-result[7])
            self.assertEqual(bound[0],worst)

    def test_open(self):
        for contract,width in WIDTH.items():
            x = Ledger(contract,10+width)
            self.assertTrue(x.reserve(11,6))
            self.assertEqual(x.balance,0)
            with self.assertRaises(ValueError):
                x.reserve(13,3)
            with self.assertRaises(ValueError):
                x.restart()
            good = encode(contract,11,1,36)
            for context,raw in ((11,good),(13,good),(12,good[:-1])):
                with self.assertRaises(ValueError):
                    x.settle(context,raw)
            self.assertEqual(x.settle(12,good),1)
            self.assertEqual(x.balance,0 if contract=="status" else 36)
            with self.assertRaises(ValueError):
                x.settle(12,good)

    def test_detached(self):
        raw = encode("implicit",1,1,12)
        self.assertEqual(decode("implicit",2,raw,18),(1,12))
        for mode in ("status","explicit","gross"):
            with self.assertRaises(ValueError):
                decode(mode,2,encode(mode,1,1,12),18)
        with self.assertRaises(ValueError):
            decode("implicit",1,b"\x25",36)
        with self.assertRaises(ValueError):
            decode("explicit",1,b"\xff\x01",36)

    def test_positive_before_harm(self):
        rows = [[(1,6,2,24),(2,3,2,6)]]
        fixed = replay(rows,"implicit",True,["continue"]*2,[(0,)],True)
        self.assertEqual(fixed["fixed"],[11])
        self.assertEqual(fixed["zero"]["success0"][2][1],2)
        empty = replay([[]],"explicit",False,["double"]*2,[(0,)],True)
        self.assertEqual(empty["worst"],[0])

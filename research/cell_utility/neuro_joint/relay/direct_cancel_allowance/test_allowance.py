from fractions import Fraction as F
from unittest import TestCase
from itertools import product
from ..direct_cancel_cells.model import LABELS,loss
from ..direct_cancel_online.blend import combine
from .limit import Account,GRID,geometry,savings,choose


class Test(TestCase):
    def test_integer_frontier(self):
        p = F(2,5),F(1,5),F(2,5)
        for i,j in product(range(4),repeat=2):
            if i+j>3:
                continue
            q = F(i,3),F(j,3),F(3-i-j,3)
            row = geometry(p,q)
            losses = []
            for k in range(GRID+1):
                candidate = combine(p,q,F(k,GRID))
                losses.append(max(loss(candidate,y)-loss(p,y) for y in LABELS))
            for b in (F(0),F(1,10),F(1,3),F(2),losses[47],losses[255],losses[-1]):
                self.assertEqual(choose(row,b),max(i for i,v in enumerate(losses) if v<=b))

    def test_no_open_credit(self):
        p = F(1,2),F(1,2),F(0)
        q = F(1),F(0),F(0)
        row = geometry(p,q)
        b = F(3,2)
        k = choose(row,b)
        self.assertEqual(k,GRID)
        one = savings(row,k,LABELS[1])
        self.assertEqual(b+one,0)
        self.assertLess(b+2*one,0)
        a = Account()
        a.forecast(row)
        with self.assertRaises(ValueError):
            a.forecast(row)
        a.confirm(LABELS[1])
        with self.assertRaises(ValueError):
            a.confirm(LABELS[1])

    def test_unchanged(self):
        p = F(1),F(0),F(0)
        self.assertEqual(choose(geometry(p,p),F(0)),GRID)
        q = F(0),F(0),F(1)
        self.assertEqual(choose(geometry(p,q),F(0)),0)
        a = Account()
        for y in LABELS*10:
            words = a.forecast(geometry(p,q))
            self.assertEqual(words[3],0)
            self.assertEqual(words[8],0)
            a.confirm(y)
            self.assertEqual((a.exact[0],a.floor[0]),(0,0))
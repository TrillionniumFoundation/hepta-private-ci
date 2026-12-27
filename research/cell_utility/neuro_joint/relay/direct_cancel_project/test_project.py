from fractions import Fraction as F
from unittest import TestCase
from ..direct_cancel_cells.model import LABELS,loss
from ..direct_cancel_online.blend import combine
from ..direct_cancel_allowance.limit import geometry,choose
from .projection import Book,V,d2,point,risk,fine,predict


def simple(n):
    return [(F(i,n),F(j,n),F(n-i-j,n)) for i in range(n+1) for j in range(n+1-i)]


class Test(TestCase):
    def test_faces(self):
        p = (F(1,3),)*3
        y = LABELS[1]
        q = V[0]
        b = F(1,10)
        mode,r,_ = point(p,q,b)
        self.assertEqual(mode,"pair")
        self.assertLess(d2(r,q),d2(p,q))
        self.assertGreater(loss(r,y),loss(p,y))
        self.assertEqual(r[1],r[2])
        self.assertLessEqual(risk(p,r),b)
        active,r,_ = point(p,(F(1,2),F(1,2),F(0)),b)
        self.assertEqual(active,"single")
        self.assertLessEqual(risk(p,r),b)
        self.assertEqual(point(p,p,b)[0],"same")
        self.assertEqual(point(p,q,F(0))[1],p)

    def test_grid(self):
        corners = simple(3)
        for p in corners:
            for q in corners:
                row = geometry(p,q)
                for b in (F(0),F(1,10**9),F(1,10),F(2)):
                    r,diag = predict(p,q,int(b*10**9),"project",row)
                    hi = fine(row,b)
                    self.assertGreaterEqual(hi,F(choose(row,b),256))
                    self.assertLessEqual(risk(p,r),b)
                    self.assertLessEqual(d2(q,r),d2(q,combine(p,q,hi)))
                    for x in corners:
                        if risk(p,x)<=b:
                            dot = sum((a-z)*(u-z) for a,z,u in zip(q,r,x,strict=True))
                            self.assertLessEqual(dot,F(1,10**12))

    def test_credit(self):
        a = Book()
        a.forecast(V[2],V[0])
        with self.assertRaises(ValueError):
            a.forecast(V[2],V[0])
        a.confirm(LABELS[2])
        with self.assertRaises(ValueError):
            a.confirm(LABELS[2])
        self.assertTrue(min(a.units.values())>=0)
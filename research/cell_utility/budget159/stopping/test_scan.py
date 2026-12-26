from fractions import Fraction as F
from unittest import TestCase
from .scan import HERE,read,best,compare,KEYS
from .evaluate import prefix


class Sweep(TestCase):
    def test_prefix(self):
        x = (4,())
        y = (1,(x,))
        self.assertTrue(prefix(y,(0,())))
        self.assertFalse(prefix(x,(0,())))
        self.assertFalse(prefix(x,y))
        self.assertFalse(prefix(y,(2,(x,))))
        self.assertTrue(prefix((3,(y,)),(3,(x,))))

    def test_order(self):
        def box(j):
            return {k:(F(j),F(j)) for k in KEYS}
        self.assertEqual(best([(0,box(1)),(4,box(2)),(3,box(2))]),3)
        a = box(1)
        a["J"] = F(1),F(3)
        with self.assertRaises(ValueError):
            best([(0,a),(4,box(2))])
        with self.assertRaises(ValueError):
            compare(a,box(2))

    def test_frozen(self):
        lock = read(HERE,"training.json")
        self.assertEqual((lock["segments"],lock["eligible"]),(490,11))
        self.assertEqual(lock["stats"],dict(calls=489,risk=489,J=271,mean=11))
        rows = [lock["archive"][str(lock["controls"][k])] for k in ("parent","primary","free")]
        self.assertEqual([r["altered"] for r in rows],[0,10,130])
        for form in ("raw","compressed"):
            p,m,u = [r[form] for r in rows]
            self.assertGreater(m["mean"][0],p["mean"][1])
            self.assertLess(u["mean"][1],p["mean"][0])

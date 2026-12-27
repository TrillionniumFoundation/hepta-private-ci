import unittest
from hashlib import sha256
from .wide_peer import envelope,parse,merge,shrink,project,solve,decide,predict

B = b"b"*32


class Wide(unittest.TestCase):
    def test_exact(self):
        a = [(0,17,3),(1,34,3)]
        y = list(predict(a,solve(a),[3,0]))
        self.assertAlmostEqual(y[0][0],17/38)
        self.assertAlmostEqual(y[0][1],17/38)
        self.assertAlmostEqual(y[1][0],1/38)
        self.assertEqual(decide(y),bytes(2))
        self.assertEqual(decide([[.5,.5-2**-25,.5-2**-24,.7]]),bytes([11]))

    def test_order(self):
        a = envelope([(0,49,3)],1,7,B)
        b = envelope([(16,34,1)],2,7,B)
        c = merge(a,b,1,2,7,B)
        self.assertEqual(c,merge(b,a,2,1,7,B))
        with self.assertRaises(ValueError):
            merge(c,b,3,2,7,B)
        with self.assertRaises(ValueError):
            parse(c,4,7,B)
        with self.assertRaises(ValueError):
            parse(c,3,7,b"x"*32)
        full = merge(c,envelope([],12,7,B),3,12,7,B)
        once = shrink(full,7,1,B)
        self.assertEqual(parse(once,15,1,B),[(0,17,3)])
        self.assertEqual(once,shrink(once,1,1,B))
        with self.assertRaises(ValueError):
            shrink(once,1,7,B)
        with self.assertRaises(ValueError):
            parse(full,15,1,B)

    def test_bad(self):
        for v in [[(0,17,1),(0,18,2)],[(16,17,1)],[(0,32,7)],[(0,17,1<<711)],
                  [(0,23,1)],[(0,255,1)],[(0,1,5)],[(0,17,0)],[(128,17,1)]]:
            with self.assertRaises(ValueError):
                envelope(v,1,7,B)
        a = envelope([(0,17,1)],1,7,B)
        for wire in [a[:-1],a+b"!",a[:40]+b"\xff"+a[41:]]:
            with self.assertRaises(ValueError):
                parse(wire,1,7,B)
        v = a[:40]+b"\x10"+a[41:-32]
        with self.assertRaises(ValueError):
            parse(v+sha256(v).digest(),1,7,B)

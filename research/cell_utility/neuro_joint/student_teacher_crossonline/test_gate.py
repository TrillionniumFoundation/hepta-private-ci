from decimal import Decimal,localcontext
import unittest

from . import gate as g


class Weights(unittest.TestCase):
    def test_floor(self):
        with localcontext() as ctx:
            ctx.prec=60
            for x in (0,1,2,3,37,g.Q//2,g.Q//2+1,g.Q-1):
                real=Decimal(2)**(-Decimal(x)/g.Q)*g.F
                self.assertGreaterEqual(real,g.POWER[x])
                self.assertLess(real-g.POWER[x],64)

    def test_ticket(self):
        k=g.Gate(16)
        adj=(0,0,1,2,1,2,2,3)
        self.assertEqual(k.predict(g.draw(1,adj,0)),(0,3))
        self.assertEqual(k.predict(g.draw(1,adj,g.R//4)),(2,20))
        self.assertEqual(k.predict(g.draw(1,adj,g.R-1)),(7,128))
        k.adjust([(1,3,0),(1,3,0),(1,128,1)])
        self.assertEqual(k.costs[1][:2],[2*((8*g.Q+16)//33)]*2)
        self.assertEqual(k.costs[1][2:],[0]*6)
        self.assertEqual(sum(k.weights(1)),g.R)

    def test_order_and_restart(self):
        a,b=g.Gate(8),g.Gate(8)
        events=[(2,1,0),(2,127,0),(2,3,0)]
        a.adjust(events)
        b.adjust(reversed(events))
        self.assertEqual(a.weights(2),b.weights(2))
        self.assertEqual(a.costs,b.costs)
        a.reset()
        self.assertEqual(a.weights(2),[g.R//8]*8)

    def test_permission(self):
        for c in range(4):
            for mask in range(1,256):
                for hit in (0,1):
                    self.assertEqual(g.inspect(g.report(c,mask,hit)),(c,mask,hit))
        with self.assertRaises(ValueError):
            g.inspect(0)
        with self.assertRaises(ValueError):
            g.inspect(2050)

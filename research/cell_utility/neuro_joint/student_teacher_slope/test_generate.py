from unittest import TestCase
from . import generate as g


class Clock(TestCase):
    def test_addresses(self):
        self.assertEqual(g.addresses(),dict(accepted=34256,rejected=31280))
        self.assertEqual(g.params(0),(-1605,0))
        self.assertEqual(g.params(2141),(-1605,-8))
        self.assertEqual(g.params(34255),(535,7))

    def test_time(self):
        self.assertEqual(g.offsets(7),[-21,-14,-7,0,7,14,21])
        self.assertEqual(g.offsets(-8),[24,16,8,0,-8,-16,-24])
        self.assertEqual(g.pack(535,-1),bytes([92,248]))
        for y,k in ((-1606,0),(536,0),(1,-9),(5,8)):
            with self.assertRaises(ValueError):
                g.pack(y,k)

    def test_step(self):
        cuts=[1,30,1124,1057,1032,2120,2140]
        rows=[[int(i>=z) for i in range(g.A)] for z in cuts]
        for k in g.INCREASE:
            shift=g.offsets(k)
            values=list(g.totals(rows,shift))
            for j,n in enumerate(values):
                self.assertEqual(n or 0,sum(int(j+k*(t-4)>=z) for t,z in enumerate(cuts,1)))

from unittest import TestCase
from . import scan as s


class Tails(TestCase):
    def test_inversion(self):
        sides=[]
        for side,j in ((75,4),(95,-6)):
            state=s.a.start(32)
            state[:]=s.a.np.where(s.a.np.arange(65)>=32+j,s.a.S,0)
            meta=dict(radius=32,center=12,terms=3,side=side,edge=1)
            sides.append(dict(state=state,info=meta))
        self.assertEqual(s.ranges(sides,944),([-3,-6],[-3,-6]))
        self.assertGreater(s.risk(sides,-3,944)[1][0],s.a.R//2)
        self.assertGreater(s.risk(sides,-4,944)[0][0],s.a.R//2)

    def test_money(self):
        self.assertEqual(s.a.Q(s.fee(944)["wire"]),s.a.Q(17608,3))

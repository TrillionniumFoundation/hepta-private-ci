import random
import unittest
from .select_window import COSTS, NONE, SEARCH, bill, meter, pack, rank, region, select


class Checks(unittest.TestCase):
    def test_exhaustive(self):
        rng = random.Random(462)
        for _ in range(48):
            rows = [(i//3,rng.randrange(0,5),tuple(rng.randrange(5) for j in range(rng.randrange(1,8))))
                    for i in range(9)]
            windows = [NONE]+[(a,b,z) for a in range(1,4) for b in range(a,5) for z in range(5)]
            actual = select(rows,3)
            for c in COSTS:
                for b,name in enumerate(SEARCH):
                    expected = max(windows,key=lambda p:rank(p,meter(rows,p,c,3),b))
                    self.assertEqual(actual[c][name],expected)

    def test_no_lookahead(self):
        right,bad = (b"",0,0,2),(b"",1,0,4)
        rows = [pack(0,[right,bad]),pack(1,[right,bad,bad])]
        self.assertEqual([bill(row,(1,17,5)) for row in rows],[(0,1),(0,1)])
        self.assertEqual([bill(row,(2,17,5)) for row in rows],[(1,1),(0,1)])
        self.assertEqual(meter(rows,(2,17,5),2),(1,2,60,-2))

    def test_endpoint(self):
        self.assertEqual(region((2,3),[(0,0),(3,8)]),
                         dict(lower="1/5",include_zero=False,upper="2/3"))
        self.assertIsNone(region((2,3),[(0,0),(5,7)]))
        self.assertIsNone(region((0,0),[(0,0)]))
        self.assertEqual(region((4,1),[(2,1)]),
                         dict(lower="0",include_zero=True,upper=None))

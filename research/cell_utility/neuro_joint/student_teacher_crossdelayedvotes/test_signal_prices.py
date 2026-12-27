from unittest import TestCase
from .signal_prices import analyze
from .prices import SILENCE


def domain(cut):
    rows=[[[0]*8 for _ in range(SILENCE+1)] for _ in range(2)]
    rows[0][0][0]=1
    rows[0][1][0]=1+cut
    rows[0][1][2]=1
    rows[1][0][0]=1
    rows[1][0][2]=1
    return analyze(rows,[0],[1,SILENCE])


class Directions(TestCase):
    def test_disjoint(self):
        self.assertEqual(domain(1)["state"],"disjoint")
        self.assertEqual(domain(2)["state"],"disjoint")

    def test_interior(self):
        result=domain(0)
        self.assertEqual(result["state"],"positive")
        self.assertEqual(result["rates"][0],"1/2")
